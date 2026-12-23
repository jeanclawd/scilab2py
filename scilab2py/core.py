"""
.. module:: session
   :synopsis: Main module for scilab2py package.
              Contains the Scilab session object Scilab2Py

.. moduleauthor:: Steven Silvester <steven.silvester@ieee.org>

"""
import os
import re
import atexit
import glob
import signal
import subprocess
import sys
import threading
import time

import numpy as np
import queue
import shutil
from tempfile import gettempdir

from scilab2py.matwrite import MatWrite, sci_str
from scilab2py.matread import MatRead
from scilab2py.utils import (
    get_nout, Scilab2PyError, get_log, Struct, _remove_temp_files)


class Scilab2Py(object):

    """Manages a Scilab session.

    Uses MAT files to pass data between Scilab and Numpy.
    The function must either exist as an file in this directory or
    on Scilab's path.

    You may provide a logger object for logging events, or the scilab.get_log()
    default will be used.  Events will be logged as debug unless verbose is set
    when calling a command, then they will be logged as info.

    Parameters
    ----------
    executable : str, optional
        Name of the Scilab executable, can be a system path.
    logger : logging object, optional
        Optional logger to use for Scilab2Py session
    timeout : float, opional
        Timeout in seconds for commands
    oned_as : {'row', 'column'}, optional
        If 'column', write 1-D numpy arrays as column vectors.
        If 'row', write 1-D numpy arrays as row vectors.}
    temp_dir : str, optional
        If specified, the session's MAT files will be created in the
        directory, otherwise a default directory is used.  This can be
        a shared memory (tmpfs) path.
    """

    def __init__(self, executable=None, logger=None, timeout=None,
                 oned_as='row', temp_dir=None, convert_to_float=True):
        """Start Scilab and create our MAT helpers
        """
        self._oned_as = oned_as
        self._temp_dir = temp_dir or gettempdir()
        self._executable = executable
        atexit.register(lambda: _remove_temp_files(self._temp_dir))
        self.timeout = timeout
        if not logger is None:
            self.logger = logger
        else:
            self.logger = get_log()
        #self.logger.setLevel(logging.DEBUG)
        self._session = None
        self._convert_to_float = convert_to_float
        self.restart()

    @property
    def convert_to_float(self):
        return self._convert_to_float

    @convert_to_float.setter
    def convert_to_float(self, value):
        self._writer.convert_to_float = value
        self._convert_to_float = value

    def __enter__(self):
        """Return Scilab object, restart session if necessary"""
        if not self._session:
            self.restart()
        return self

    def __exit__(self, type, value, traceback):
        """Close session"""
        self.exit()

    def exit(self):
        """Closes this Scilab session and removes temp files
        """
        if self._session:
            self._session.close()
        self._session = None
        try:
            self._writer.remove_file()
            self._reader.remove_file()
        except Scilab2PyError as e:
            self.logger.debug(e)

    def push(self, name, var, verbose=False, timeout=None):
        """
        Put a variable or variables into the Scilab session.

        Parameters
        ----------
        name : str or list
            Name of the variable(s).
        var : object or list
            The value(s) to pass.
        timeout : float
            Time to wait for response from Scilab (per character).

        Examples
        --------
        >>> from scilab2py import Scilab2Py
        >>> sci = Scilab2Py()
        >>> y = [1, 2]
        >>> sci.push('y', y)
        >>> sci.pull('y')
        array([[1., 2.]])
        >>> sci.push(['x', 'y'], ['spam', [1., 2., 3., 4.]])
        >>> sci.pull(['x', 'y'])  # doctest: +SKIP
        ['spam', array([[1., 2., 3., 4.]])]

        Note
        ----
        Integer type arguments will be converted to floating point
        unless `convert_to_float=False`.
        """
        if isinstance(name, (str)):
            vars_ = [var]
            names = [name]
        else:
            vars_ = var
            names = name

        for name in names:
            if name.startswith('_'):
                raise Scilab2PyError('Invalid name {0}'.format(name))
        _, load_line = self._writer.create_file(vars_, names)
        self.eval(load_line, verbose=verbose, timeout=timeout)

    def pull(self, var, verbose=False, timeout=None):
        """
        Retrieve a value or values from the Scilab session.

        Parameters
        ----------
        var : str or list
            Name of the variable(s) to retrieve.
        timeout : float
            Time to wait for response from Scilab (per character).

        Returns
        -------
        out : object
            Object returned by Scilab.

        Raises:
          Scilab2PyError
            If the variable does not exist in the Scilab session.

        Examples:
          >>> from scilab2py import Scilab2Py
          >>> sci = Scilab2Py()
          >>> y = [1, 2]
          >>> sci.push('y', y)
          >>> sci.pull('y')
          array([[1., 2.]])
          >>> sci.push(['x', 'y'], ['spam', [1, 2, 3, 4]])
          >>> sci.pull(['x', 'y'])  # doctest: +SKIP
          ['spam', array([[1., 2., 3., 4.]])]

        """
        if isinstance(var, (str)):
            var = [var]
        argout_list, save_line = self._reader.setup(len(var), var)
        data = self.eval(save_line, verbose=verbose, timeout=timeout)
        if isinstance(data, dict) and not isinstance(data, Struct):
            return [data.get(v, None) for v in argout_list]
        else:
            return data

    def eval(self, cmds, verbose=True, timeout=None, log=True,
             plot_dir=None, plot_name='plot', plot_format='png',
             plot_width=620, plot_height=590, return_both=False):
        """
        Perform Scilab command or commands.

        Parameters
        ----------
        cmd : str or list
            Commands(s) to pass directly to Scilab.
        verbose : bool, optional
             Log Scilab output at info level.
        timeout : float
            Time to wait for response from Scilab (per character).
                plot_dir: str, optional
            If specificed, save the session's plot figures to the plot
            directory instead of displaying the plot window.
        plot_name : str, optional
            Saved plots will start with `plot_name` and
            end with "_%%.xxx' where %% is the plot number and
            xxx is the `plot_format`.
        plot_format: str, optional
            The format in which to save the plot (PNG by default).
        plot_width: int, optional
            The plot with in pixels.
        plot_height: int, optional
            The plot height in pixels.
        return_both : bool, optional
            If True, return an (printed output, value) tuple. If "ans =" is in the printed output,
            the printed output will have that portion removed.

        Returns
        -------
        out : str
            Results printed by Scilab.

        Raises
        ------
        Scilab2PyError
            If the command(s) fail.

        """
        if not self._session:
            raise Scilab2PyError('No Scilab Session')

        if isinstance(cmds, (str)):
            cmds = [cmds]

        if verbose and log:
            [self.logger.info(line) for line in cmds]

        elif log:
            [self.logger.debug(line) for line in cmds]

        if timeout is None:
            timeout = self.timeout

        pre_call = ''
        post_call = ''

        # gdf() only exists when Scilab has graphics (not with -nwni)
        pre_call += '''
        if isdef("gdf") then
         h = gdf();
         h.figure_position = [0, 0];
         h.figure_size = [%(plot_width)s,%(plot_height)s];
         h.axes_size = [%(plot_width)s * 0.98, %(plot_height)s * 0.8];
        end
        ''' % locals()

        if not plot_dir is None:
            plot_dir = plot_dir.replace("\\", "/")

            spec = '%(plot_dir)s/%(plot_name)s*.%(plot_format)s' % locals()
            existing = glob.glob(spec)
            plot_offset = len(existing)

            pre_call += '''
                if getscilabmode() <> "NWNI" then
                    close all;
                end
                function handle_all_fig()
                   ids_array=winsid();
                   for i=1:length(ids_array)
                      id=ids_array(i);
                      outfile = sprintf('%(plot_dir)s/__ipy_sci_fig_%%03d', i + %(plot_offset)s);
                      if '%(plot_format)s' == 'jpg' then
                        xs2jpg(id, outfile + '.jpg');
                      elseif '%(plot_format)s' == 'jpeg' then
                        xs2jpg(id, outfile + '.jpeg');
                      elseif '%(plot_format)s' == 'png' then
                        xs2png(id, outfile);
                      else
                        xs2svg(id, outfile);
                      end
                      close(get_figure_handle(id));
                   end
                endfunction
                ''' % locals()

            post_call += ('if getscilabmode() <> "NWNI" then '
                          'handle_all_fig(); end')

        try:
            resp = self._session.evaluate(cmds, verbose, log, self.logger,
                                          timeout=timeout, pre_call=pre_call,
                                          post_call=post_call)
        except KeyboardInterrupt:
            self.restart()
            raise Scilab2PyError('Session Interrupted, Restarting')

        outfile = self._reader.out_file

        data = None
        if os.path.exists(outfile) and os.stat(outfile).st_size:
            try:
                data = self._reader.extract_file()
            except (TypeError, IOError) as e:
                self.logger.debug(e)

        resp = resp.strip()

        if resp:
            if verbose:
                print(resp)
            self.logger.info(resp)

        if return_both:
            return resp, data
        else:
            return data

    def restart(self):
        """Restart an Scilab session in a clean state
        """
        if self._session:
            self._session.close()
        self._reader = MatRead(self._temp_dir)
        self._writer = MatWrite(self._temp_dir, self._oned_as,
                                self._convert_to_float)
        self._session = _Session(self._executable,
                                 self._reader.out_file, self.logger)

    # --------------------------------------------------------------
    # Private API
    # --------------------------------------------------------------

    def _make_scilab_command(self, name, doc=None):
        """Create a wrapper to an Scilab procedure or object

        Adapted from the mlabwrap project

        """
        def scilab_command(*args, **kwargs):
            """ Scilab command """
            kwargs['nout'] = get_nout()
            if name == 'getd':
                kwargs['nout'] = 0
            kwargs['verbose'] = kwargs.get('verbose', False)
            return self._call(name, *args, **kwargs)

        # convert to ascii for pydoc
        try:
            doc = doc.encode('ascii', 'replace').decode('ascii')
        except UnicodeDecodeError as e:
            self.logger.debug(e)

        scilab_command.__doc__ = "\n" + doc
        scilab_command.__name__ = name

        return scilab_command

    def _call(self, func, *inputs, **kwargs):
        """
        Scilab2Py Parameters
        ----------
        inputs : array_like
            Variables to pass to the function.
        nout : int, optional
            Number of output arguments.
            This is set automatically based on the number of
            return values requested.
            You can override this behavior by passing a
            different value.
        verbose : bool, optional
             Log Scilab output at info level.
                plot_dir: str, optional
            If specificed, save the session's plot figures to the plot
            directory instead of displaying the plot window.
        plot_name : str, optional
            Saved plots will start with `plot_name` and
            end with "_%%.xxx' where %% is the plot number and
            xxx is the `plot_format`.
        plot_format: str, optional
            The format in which to save the plot (PNG by default).
        kwargs : dictionary, optional
            Key - value pairs to be passed as prop - value inputs to the
            function.  The values must be strings or numbers.

        Returns
        -------
        out : value
            Value returned by the function.

        Raises
        ------
        Scilab2PyError
            If the function call is unsucessful.

        Notes
        -----
        Integer type arguments will be converted to floating point
        unless `convert_to_float=False`.
        """
        nout = kwargs.pop('nout', get_nout())

        argout_list = ['ans']
        if '=' in func:
            nout = 0

        # these three lines will form the commands sent to Scilab
        # load("-v6", "infile", "invar1", ...)
        # [a, b, c] = foo(A, B, C)
        # save("-v6", "outfile", "outvar1", ...)
        load_line = call_line = save_line = ''

        prop_vals = []
        eval_kwargs = {}
        for (key, value) in kwargs.items():
            if key in ['verbose', 'timeout'] or key.startswith('plot_'):
                eval_kwargs[key] = value
                continue
            if isinstance(value, (str, int, float)):
                prop_vals.append('"%s", %s' % (key, repr(value)))
            else:
                msg = 'Keyword arguments must be a string or number: '
                msg += '%s = %s' % (key, value)
                raise Scilab2PyError(msg)
        prop_vals = ', '.join(prop_vals)

        if nout:
            # create a dummy list of var names ("a", "b", "c", ...)
            # use ascii char codes so we can increment
            argout_list, save_line = self._reader.setup(nout)
            call_line = '[{0}] = '.format(', '.join(argout_list))

        call_line += func + '('

        if inputs:
            argin_list, load_line = self._writer.create_file(inputs)
            call_line += ', '.join(argin_list)

        if prop_vals:
            if inputs:
                call_line += ', '
            call_line += prop_vals

        call_line += ');'

        # create the command and execute in octave
        cmd = [load_line, call_line, save_line]
        data = self.eval(cmd, **eval_kwargs)

        if isinstance(data, dict) and not isinstance(data, Struct):
            data = [data.get(v, None) for v in argout_list]
            if len(data) == 1 and data[0] is None:
                data = None

        return data

    def _get_doc(self, name):
        """
        Get the documentation of an Scilab procedure or object.

        Parameters
        ----------
        name : str
            Function name to search for.

        Returns
        -------
        out : str
          Documentation string.

        Raises
        ------
        Scilab2PyError
           If the procedure or object does not exist.

        """
        doc = "No documentation available for `%s`" % name

        try:
            typeof = self.eval('typeof(%s)' % name, verbose=False)

        except Scilab2PyError:
            raise Scilab2PyError('Could not find function named `%s`' % name)

        if typeof == 'fptr':
            doc = "`%s` is a built-in Scilab function." % name

        elif typeof == 'function':
            # fun2string was removed in Scilab 6; rebuild the source instead
            try:
                lines = self.eval('tree2code(macr2tree(%s))' % name,
                                  verbose=False)
            except Scilab2PyError as e:
                self.logger.debug(e)
                lines = None
            if isinstance(lines, str):
                lines = lines.splitlines()
            elif lines is not None:
                lines = [str(line) for line in np.ravel(lines)]
            if lines:
                header = lines[0].strip()
                if header.startswith('function'):
                    header = header[len('function'):].strip()
                docs = [header, ' ']
                in_doc = False
                for line in lines[1:]:
                    line = line.strip()
                    if line.startswith('//'):
                        docs.append(line[2:])
                        in_doc = True
                    elif in_doc or line:
                        break
                doc = '\n'.join(docs)

        default = self._call.__doc__
        doc += '\n' + '\n'.join([line[8:] for line in default.splitlines()])

        return doc

    def __getattr__(self, attr):
        """Automatically creates a wapper to an Scilab function or object.

        Adapted from the mlabwrap project.

        """
        # needed for help(Scilab2Py())
        if attr == '__file__':
            return __file__
        if attr.startswith('__'):
            return super(Scilab2Py, self).__getattr__(attr)
        # close_ -> close
        if attr[-1] == "_":
            name = attr[:-1]
        else:
            name = attr
        doc = self._get_doc(name)
        scilab_command = self._make_scilab_command(name, doc)
        #!!! attr, *not* name, because we might have python keyword name!
        setattr(self, attr, scilab_command)
        return scilab_command


def find_executable():
    """Locate a Scilab executable.

    Order: the ``SCILAB_EXECUTABLE`` environment variable, then
    ``scilab`` / ``Scilex`` / ``scilab-cli`` on the PATH, then the bin
    directory of ``SCILAB_HOME``.
    """
    env = os.environ.get('SCILAB_EXECUTABLE')
    if env:
        return env
    names = ['Scilex', 'scilab'] if os.name == 'nt' else ['scilab', 'scilab-cli']
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    home = os.environ.get('SCILAB_HOME')
    if home:
        for name in names:
            path = shutil.which(name, path=os.path.join(home, 'bin'))
            if path:
                return path
    return None


class _Reader(object):

    """Read characters from an Scilab session in a thread.
    """

    def __init__(self, fid, queue):
        self.fid = fid
        self.queue = queue
        self.thread = threading.Thread(target=self.read_incoming, daemon=True)
        self.thread.start()

    def read_incoming(self):
        """Read text a chunk at a time, parse it into lines and put them
        in the queue. Puts None when Scilab goes away.

        This thread owns the read fd and closes it itself: if another
        thread closed it, the number could be reused by the next session's
        pty and this thread would go on stealing that session's output.
        """
        buf = ''
        try:
            while 1:
                try:
                    data = os.read(self.fid, 1024)
                except OSError:  # EIO: the pty's other end is gone
                    data = b''
                if not data:
                    break
                buf += data.decode('utf8', 'replace')
                lines = buf.splitlines()
                for line in lines[:-1]:
                    self.queue.put(line)
                if buf.endswith('\n'):
                    self.queue.put(lines[-1])
                    buf = ''
                else:
                    buf = lines[-1]
        finally:
            try:
                os.close(self.fid)
            except OSError:  # pragma: no cover
                pass
            self.queue.put(None)


class _Session(object):

    """Low-level session Scilab session interaction.
    """

    def __init__(self, executable, outfile, logger):
        self.timeout = int(1e6)
        self.read_queue = queue.Queue()
        self.executable = executable
        self.proc = self.start(executable)
        self._first = True
        self._seq = 0
        self._ran = 0  # commands Scilab has started running
        self.stdout = sys.stdout
        self.outfile = outfile
        self.set_timeout()
        self.logger = logger
        atexit.register(self.close)

    def start(self, executable):
        """
        Start an Scilab session in a subprocess.

        Parameters
        ==========
        executable : str
            Name or path to Scilab process.

        Returns
        =======
        out : fid
            File descriptor for the Scilab subprocess

        Raises
        ======
        Scilab2PyError
            If the session is not opened sucessfully.

        Notes
        =====
        Scilab is started without a GUI: ``-nw`` for the full build,
        ``-nwni`` for the CLI-only build.

        """
        errmsg = ('\n\nScilab not found. Put scilab (or scilab-cli) on the '
                  'PATH, or set SCILAB_EXECUTABLE to its full path.')
        ON_POSIX = 'posix' in sys.builtin_module_names
        rpipe, self.wfid = os.pipe()
        if ON_POSIX:
            # Scilab block-buffers its output when stdout is a pipe, so
            # nothing comes back until stdin closes. Give it a pty for
            # output, with echo off so our commands are not read back.
            # (A pty for stdin too makes Scilab start its line editor,
            # which echoes every keystroke with escape codes.)
            import pty
            import termios
            self.rfid, wpipe = pty.openpty()
            attr = termios.tcgetattr(wpipe)
            attr[3] &= ~termios.ECHO
            termios.tcsetattr(wpipe, termios.TCSANOW, attr)
        else:
            self.rfid, wpipe = os.pipe()
        kwargs = dict(close_fds=ON_POSIX, bufsize=0, stdin=rpipe,
                      stderr=wpipe, stdout=wpipe)
        if ON_POSIX:
            # Launchers such as Debian's /usr/bin/scilab-cli are shell
            # scripts that run the real binary as a child. A process group
            # lets us signal and clean up the whole tree.
            kwargs['start_new_session'] = True

        if os.name == 'nt':
            CREATE_NO_WINDOW = 0x08000000  # Windows-specific
            flags = subprocess.CREATE_NEW_PROCESS_GROUP + CREATE_NO_WINDOW
            kwargs['creationflags'] = flags

        executable = executable or find_executable()
        if executable is None:
            raise Scilab2PyError(errmsg)
        # The GUI build ("scilab") takes -nw; the CLI-only build
        # ("scilab-cli", e.g. Debian/Ubuntu's scilab-cli) takes -nwni.
        flag = '-nwni' if 'cli' in os.path.basename(executable) else '-nw'

        try:
            proc = subprocess.Popen([executable, flag], **kwargs)
        except OSError:  # pragma: no cover
            raise Scilab2PyError(errmsg)
        else:
            # the child owns these ends now; keeping them open here would
            # hide EOF when Scilab exits
            os.close(rpipe)
            os.close(wpipe)
            self.reader = _Reader(self.rfid, self.read_queue)
            return proc

    def _handshake(self, attempts=5, wait=5):
        """Wait until Scilab is reading commands.

        Scilab drops input written while it is still starting up, so we
        wait for its banner, then send an idempotent ping until it answers.
        """
        ack = chr(6)
        try:
            self.readline(timeout=60)  # banner
        except Scilab2PyError:
            pass
        for _ in range(attempts):
            self.write('try; getd("."); catch; lasterror(); end; disp(ascii(6));\n')
            t0 = time.time()
            while time.time() - t0 < wait:
                try:
                    line = self.read_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                if line is None:
                    raise Scilab2PyError('Scilab exited during startup')
                if ack in line:
                    # drain duplicate acks from earlier pings
                    time.sleep(0.2)
                    while True:
                        try:
                            self.read_queue.get_nowait()
                        except queue.Empty:
                            break
                    self._first = False
                    return
        raise Scilab2PyError('Scilab did not respond after startup')

    def _respawn(self):
        """Replace a stalled Scilab process with a fresh one."""
        self.close()
        self.read_queue = queue.Queue()
        self.proc = self.start(self.executable)
        self._handshake()

    def set_timeout(self, timeout=None):
        if timeout is None:
            timeout = int(1e6)
        self.timeout = timeout

    def evaluate(self, cmds, verbose=True, log=True, logger=None, timeout=None,
                 pre_call='', post_call=''):
        """Perform the low-level interaction with an Scilab Session
        """

        self.logger = logger

        if not timeout is None:
            self.set_timeout(timeout)

        if not self.proc:
            raise Scilab2PyError('Session Closed, try a restart()')

        if self._first:
            self._handshake()

        if os.path.exists(self.outfile):
            try:
                os.remove(self.outfile)
            except OSError as e:
                self.logger.debug(e)

        outfile = self.outfile
        outfile_lit = sci_str(outfile)

        # use ascii code 2 for start of text, 3 for end of text, and
        # 24 to signal an error
        expr = '\n'.join(cmds)

        # scilab cannot handle "#" commented lines
        # try and remove them
        expr = re.sub(r'(?:\A|\n)\s*#', '//', expr)

        # Markers: ascii 2 = start, 3 = end, 24 = error. Each carries the
        # command's sequence number so stale or duplicated output from an
        # earlier command can never be mistaken for this one's.
        self._seq += 1
        seq = self._seq
        tag = '|%d|' % seq
        start, end, err = chr(2) + tag, chr(3) + tag, chr(24) + tag
        mark = 'disp(ascii(%%d) + "%s");' % tag
        m_start, m_end, m_err = mark % 2, mark % 3, mark % 24

        output = """
        if exists("s2p__seq") == 0 then
            s2p__seq = 0;
        end
        if s2p__seq < %(seq)d then
        s2p__seq = %(seq)d;
        %(pre_call)s

        clear("ans");
        clear("a__");
        clear("_ans");

        try
            %(m_start)s
            %(expr)s
            if exists("ans") == 1 then
               _ans = ans;
            end
        catch
            disp(lasterror());
            %(m_err)s
        end


        if exists("_ans") == 1
            if type(_ans) == 4 then
                   _ans = double(_ans)
            end
            if or(type(_ans) == [1,2,3,5,6,7,8,10]) then
                    if exists("a__") == 0 then
                        try
                            savematfile(%(outfile_lit)s, "-v6", "_ans");
                        catch
                            disp(_ans)
                        end
                    end
                elseif type(_ans)
                    disp(_ans);
                end
        end

        %(post_call)s

        %(m_end)s
        end
        """ % locals()

        if len(cmds) == 5:
            main_line = cmds[2].strip()
        else:
            main_line = '\n'.join(cmds)

        self.logger.debug(output)

        # Scilab's piped-stdin reader loses multi-line blocks, so run the
        # wrapper from a script file and send a single line.
        script = os.path.splitext(self.outfile)[0] + '_cmd.sce'
        with open(script, 'w', encoding='utf-8') as fid:
            fid.write(output + '\n')
        # If anything fails outside the wrapper's own try block (e.g. a
        # syntax error, which stops exec from parsing the file), still emit
        # the markers so we never wait forever. The s2p__seq guard makes the
        # line idempotent, so it is safe to send it again.
        line = ('try; exec(%s, -1); catch; '
                'if exists("s2p__seq") == 0 then s2p__seq = 0; end; '
                'if s2p__seq < %d then s2p__seq = %d; %s disp(lasterror()); '
                '%s %s end; end\n'
                % (sci_str(script), seq, seq, m_start, m_err, m_end))
        self.write(line)

        # The start marker is the first thing the wrapper prints, so it
        # comes back within milliseconds. Occasionally (seen under load,
        # mostly right after startup) Scilab 2024 reads a command and never
        # runs it, and nothing wakes it up again. For a session that has
        # not run anything yet we can start a new Scilab and retry with no
        # loss of state; otherwise report it instead of hanging forever.
        stall = float(os.environ.get('SCILAB2PY_STALL_TIMEOUT', 10))
        respawns = 0
        while True:
            try:
                self.expect(re.escape(start), timeout=stall, interrupt=False)
                break
            except Scilab2PyError:
                if self._ran == 0 and respawns < 2 and self.proc:
                    respawns += 1
                    self.logger.debug('Scilab stalled before running '
                                      'anything; starting a new one')
                    self._respawn()
                    self.write(line)
                    continue
                raise Scilab2PyError(
                    'Scilab stopped responding (no reply within %ss). '
                    'Call restart() to start a new session.' % stall)
        self._ran += 1
        self._first = False

        debug_prompt = ("Type 'resume' or 'abort' to return to "
                        "standard level prompt.")

        resp = []
        while 1:
            line = self.readline()

            if end in line:
                break

            elif err in line:
                msg = ('Scilab2Py tried to run:\n"""\n{0}\n"""\n'
                       'Scilab returned:\n{1}'
                       .format(main_line, '\n'.join(resp)))
                raise Scilab2PyError(msg)

            elif chr(2) in line or chr(3) in line or chr(24) in line:
                continue  # a marker from another (stale) command

            elif line.strip() == debug_prompt:
                self.interact('-1->')

            if verbose and logger:
                logger.info(line)

            elif log and logger:
                logger.debug(line)

            if resp or line.strip():
                resp.append(line)

        return '\n'.join(resp).rstrip()

    def interrupt(self):
        if os.name != 'nt' and self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGINT)
            except ProcessLookupError:  # pragma: no cover
                pass

    def expect(self, strings, timeout=None, interrupt=True):
        """Look for a string or strings in the incoming data"""
        if not isinstance(strings, list):
            strings = [strings]
        lines = []
        while 1:
            line = self.readline(timeout, interrupt=interrupt)
            lines.append(line)
            if line:
                for string in strings:
                    if re.search(string, line):
                        return '\n'.join(lines)

    def readline(self, timeout=None, interrupt=True):
        """Return the next non-blank line from Scilab.

        Raises Scilab2PyError on timeout (after interrupting Scilab unless
        `interrupt` is False) or if Scilab has exited.
        """
        if timeout is None:
            timeout = self.timeout
        deadline = time.time() + timeout
        while 1:
            remaining = deadline - time.time()
            if remaining <= 0:
                if interrupt:
                    self.interrupt()
                raise Scilab2PyError('Timed out')
            try:
                val = self.read_queue.get(timeout=min(remaining, 0.5))
            except queue.Empty:
                continue
            if val is None:
                self.close()
                raise Scilab2PyError('Scilab session closed')
            if val.strip():
                return val

    def write(self, message):
        """Write a message to the process using utf-8 encoding"""
        os.write(self.wfid, message.encode('utf-8'))

    def interact(self, prompt='- 1->'):
        """Manage an Scilab Debug Prompt interaction"""
        msg = 'Entering Scilab Debug Prompt...\n%s' % prompt
        self.stdout.write(msg)
        while 1:
            try:
                inp = input()
            except EOFError:
                return
            if inp in ['exit', 'quit', 'resume', 'abort',
                       'exit()', 'quit()']:
                inp = 'resume'
            msg = 'disp(ascii(2));' + inp + '\ndisp(ascii(3))\n'
            self.write(msg)
            if inp == 'resume':
                self.write('resume\n')
                self.write('clear _\n')
                return
            self.expect(chr(2))
            output = self.expect(chr(3))
            output = output[:output.index(chr(3))].rstrip()
            self.stdout.write(output + '\n\n')
            self.stdout.write(prompt)

    def close(self):
        """Cleanly close a Scilab session
        """
        if self.proc is None:
            return

        try:
            self.write('\nexit\n')
        except OSError:  # pragma: no cover
            pass

        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
        except Exception as e:  # pragma: no cover
            self.logger.debug(e)
        # The launcher may have exited while the real binary lives on in
        # its process group: make sure the whole group is gone.
        if os.name != 'nt':
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(self.proc.pid, sig)
                except (ProcessLookupError, PermissionError):
                    break
                time.sleep(0.1)
        else:  # pragma: no cover
            self.proc.terminate()
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:  # pragma: no cover
            self.proc.kill()

        # Only the write end is ours to close; the reader thread closes the
        # read end once Scilab is gone (see _Reader.read_incoming).
        try:
            os.close(self.wfid)
        except (OSError, AttributeError):  # pragma: no cover
            pass
        self.proc = None

    def __del__(self):
        try:
            self.close()
        except:
            pass
