.. :changelog:

Release History
---------------

0.7.0 (unreleased)
++++++++++++++++++
- Python 3.11+ only; drop Python 2 compat module, ``imp`` and ``setDaemon``.
- Packaging moved to ``pyproject.toml`` (hatchling); GitHub Actions CI against
  real Scilab (apt 2024.0.0 and the 2027.0.0 tarball).
- Support Scilab 2024+: ``ascii()`` markers instead of ``char()``, pty output,
  script-file execution, startup handshake, ``-nwni`` for ``scilab-cli``.
- Executable discovery via ``SCILAB_EXECUTABLE`` / PATH / ``SCILAB_HOME``.
- ``get_nout`` and ``Struct`` auto-nesting rewritten on ``dis`` for 3.11+ bytecode.
- The shared ``scilab2py.scilab`` session is now created lazily.
- Fix a hang on close/restart: the old session's reader thread could keep
  reading a reused fd number and steal the next session's output. The reader
  thread now owns and closes its fd.
- Scilab runs in its own process group, so ``exit()`` also stops the real
  binary behind launcher scripts such as Debian's ``scilab-cli`` (which used
  to leave orphaned processes behind).
- Commands are tagged with sequence numbers; a syntax error or an error
  outside the wrapper raises ``Scilab2PyError`` instead of hanging.
- Stall detection (``SCILAB2PY_STALL_TIMEOUT``, default 10 s): a fresh
  session whose Scilab never starts a command is transparently replaced;
  otherwise an error is raised instead of waiting forever.
- No more busy-wait polling while waiting for Scilab output.

0.6.0 (2015-01-17)
++++++++++++++++++
- Add `convert_to_float` property that is True by default.
- Suppress output in dynamic function calls (using ';')


0.5.0 (2014-10-11)
++++++++++++++++++
- Make `eval` output match Octave session output.
  If verbose=True, print all Octave output.
  Return the last "ans" from Octave, if available.
  If you need the response, use `return_both` to get the
  `(resp, ans)` pair back
- As a result of the previous, Syntax Errors in Scilab code
  will now result in a closed session.
- Fix sizing of plots when in inline mode.
- Numerous corner case bug fixes.


0.4.0 (2014-08-30)
++++++++++++++++++
- Add suppport for Scilab 5.4


0.3.0 (2014-08-23)
++++++++++++++++++
- Allow keyword arguments in functions: `scilab.plot([1,2,3], linewidth=2))`
  These are translated to ("prop", value) arguments to the function.
- Add option to show plotting gui with `-g` flag in ScilabMagic.
- Add ability to specify the Scilab executable as a keyword argument to
  the Scilab2Py object.
 - Add specifications for plot saving instead of displaying plots to `eval` and
    dynamic functions.


0.2.0 (2014-08-14)
++++++++++++++++++
- Streamline API to mirror Oct2Py 2.0.0
- Python 3 support
- Bug fixes and usability improvements.


0.1.0 (2014-08-12)
++++++++++++++++++

- Initial Release
