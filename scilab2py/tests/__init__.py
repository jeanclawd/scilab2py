"""
scilab2py_test - Test value passing between python and Scliab.

Known limitations
-----------------
* The following Numpy array types cannot be sent directly via a MAT file.  The
float16/96/128 and complex192/256 can be recast as float64 and complex128.
   ** float16('e')
   ** float96('g')
   ** float128
   ** complex192('G')
   ** complex256
   ** read-write buffer('V')
"""
import os
import sys


if not os.name == 'nt':
    # needed for testing support
    if not hasattr(sys.stdout, 'buffer'):  # pragma: no cover
        class Dummy(object):

            def write(self):
                pass
        try:
            sys.stdout.buffer = Dummy()
        except AttributeError:
            pass


def _graphics_available():
    """True if the Scilab we will drive has a graphics stack.

    The CLI-only build (``scilab-cli``, ``-nwni``) has no plot/figure/set.
    """
    from scilab2py.core import find_executable
    exe = find_executable() or ''
    return 'cli' not in os.path.basename(exe)


HAS_GRAPHICS = _graphics_available()
