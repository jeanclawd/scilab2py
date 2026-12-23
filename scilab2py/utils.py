"""
.. module:: utils
   :synopsis: Miscellaneous helper constructs

.. moduleauthor:: Steven Silvester <steven.silvester@ieee.org>

"""
import os
import inspect
import dis
import tempfile
import sys


def _remove_temp_files(dirname):
    """
    Remove the created mat files in the user's temp folder
    """
    import os
    import glob

    for fname in (glob.glob(os.path.join(dirname, 'tmp*.mat')) +
                  glob.glob(os.path.join(dirname, 'tmp*_cmd.sce'))):
        try:
            os.remove(fname)
        except OSError:  # pragma: no cover
            pass


def _next_instructions(frame):
    """Yield the instructions that follow the one `frame` is executing."""
    lasti = frame.f_lasti
    for ins in dis.get_instructions(frame.f_code):
        if ins.offset > lasti:
            yield ins


def get_nout():
    """
    Return the number of return values the caller is expecting.

    Looks at the instruction that follows the call in the caller's frame:
    ``a, b = sci.foo()`` -> 2, a bare ``sci.foo()`` statement -> 0,
    anything else -> 1.

    Returns
    =======
    out : int
        Number of arguments expected by caller.

    """
    # step out of get_nout and out of the function that called us
    frame = inspect.currentframe().f_back.f_back
    try:
        ins = next(_next_instructions(frame))
    except StopIteration:  # pragma: no cover
        return 1
    finally:
        del frame
    if ins.opname == 'UNPACK_SEQUENCE':
        return ins.argval
    if ins.opname in ('POP_TOP', 'PRINT_EXPR'):
        return 0
    return 1


def create_file(temp_dir):
    """
    Create a MAT file with a random name in the temp directory

    Parameters
    ==========
    temp_dir : str, optional
        If specified, the file will be created in that directory,
    otherwise a default directory is used.

    Returns
    =======
    out : str
        Random file name with the desired extension
    """
    temp_file = tempfile.NamedTemporaryFile(suffix='.mat', delete=False,
                                            dir=temp_dir)
    temp_file.close()
    return os.path.abspath(temp_file.name)


class Scilab2PyError(Exception):
    """ Called when we can't open Scilab or Scilab throws an error
    """
    pass


class Struct(dict):
    """
    Scilab style struct, enhanced.

    Supports dictionary and attribute style access.  Can be pickled,
    and supports code completion in a REPL.

    Examples
    ========
    >>> from pprint import pprint
    >>> from scilab2py import Struct
    >>> a = Struct()
    >>> a.b = 'spam'  # a["b"] == 'spam'
    >>> a.c["d"] = 'eggs'  # a.c.d == 'eggs'
    >>> pprint(a)
    {'b': 'spam', 'c': {'d': 'eggs'}}
    """
    def __getattr__(self, attr):
        """Access the dictionary keys for unknown attributes."""
        try:
            return self[attr]
        except KeyError:
            msg = "'Struct' object has no attribute %s" % attr
            raise AttributeError(msg)

    def __getitem__(self, attr):
        """
        Get a dict value; create a Struct if requesting a Struct member.

        Do not create a key if the attribute starts with an underscore.
        """
        if attr in self.keys() or attr.startswith('_'):
            return dict.__getitem__(self, attr)
        frame = inspect.currentframe()
        # step into the function that called us
        if frame.f_back.f_back and self._is_allowed(frame.f_back.f_back):
            dict.__setitem__(self, attr, Struct())
        elif self._is_allowed(frame.f_back):
            dict.__setitem__(self, attr, Struct())
        return dict.__getitem__(self, attr)

    def _is_allowed(self, frame):
        """True if the calling frame is assigning into a nested member.

        ``s.a.b = 1``, ``s.a.b.c = 1`` and ``s.a['b'] = 1`` are allowed;
        plain reads such as ``s.a`` are not.
        """
        for ins in _next_instructions(frame):
            if ins.opname in ('LOAD_ATTR', 'LOAD_CONST', 'LOAD_SMALL_INT',
                              'LOAD_METHOD', 'CACHE'):
                continue
            return ins.opname in ('STORE_ATTR', 'STORE_SUBSCR')
        return False

    __setattr__ = dict.__setitem__
    __delattr__ = dict.__delitem__

    @property
    def __dict__(self):
        """Allow for code completion in a REPL"""
        return self.copy()


def get_log(name=None):
    """Return a console logger.

    Output may be sent to the logger using the `debug`, `info`, `warning`,
    `error` and `critical` methods.

    Parameters
    ----------
    name : str
        Name of the log.

    References
    ----------
    .. [1] Logging facility for Python,
           http://docs.python.org/library/logging.html

    """
    import logging

    if name is None:
        name = 'scilab2py'
    else:
        name = 'scilab2py.' + name

    log = logging.getLogger(name)
    log.setLevel(logging.WARN)
    return log


def _setup_log():
    """Configure root logger.

    """
    import logging

    try:
        handler = logging.StreamHandler(stream=sys.stdout)
    except TypeError:  # pragma: no cover
        handler = logging.StreamHandler(strm=sys.stdout)

    log = get_log()
    log.addHandler(handler)
    log.setLevel(logging.WARN)
    log.propagate = False

_setup_log()
