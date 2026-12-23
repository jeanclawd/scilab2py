# -*- coding: utf-8 -*-
"""
Scilab2Py is a means to seamlessly call Scilab functions from Python.
It manages the Scilab session for you, sharing data behind the scenes using
MAT files.  Usage is as simple as:

.. code-block:: python

    >>> import scilab2py
    >>> sci = scilab2py.Scilab2Py()
    >>> x = sci.zeros(3,3)
    >>> print(x, x.dtype)  # doctest: +SKIP
    [[ 0.  0.  0.]
     [ 0.  0.  0.]
     [ 0.  0.  0.]] float64

"""


__title__ = 'scilab2py'
__version__ = '0.7.0.dev0'
__author__ = 'Steven Silvester'
__license__ = 'MIT'
__copyright__ = 'Copyright 2014 Steven Silvester'
__all__ = ['Scilab2Py', 'Scilab2PyError', 'scilab', 'Struct', 'demo',
           'speed_check', 'thread_check', '__version__', 'get_log',
           'kill_scilab']

import os

from .core import Scilab2Py, Scilab2PyError
from .utils import Struct, get_log
from .demo import demo
from .speed_check import speed_check
from .thread_check import thread_check

_scilab = None


def __getattr__(name):
    """Create the shared ``scilab2py.scilab`` session on first use.

    Older versions started Scilab as a side effect of ``import scilab2py``.
    """
    global _scilab
    if name == 'scilab':
        if _scilab is None:
            _scilab = Scilab2Py()
        return _scilab
    raise AttributeError('module %r has no attribute %r' % (__name__, name))


def kill_scilab():
    """Kill all Scilab instances (cross-platform).

    This will restart the shared ``scilab`` instance if it was created.
    Any other Scilab2Py objects must be restarted by the caller.
    """
    if os.name == 'nt':
        os.system('taskkill /im Scilex /f')
    else:
        os.system('killall -9 scilab scilab-bin scilab-cli-bin 2>/dev/null')
    if _scilab is not None:
        _scilab.restart()
