Scilab2Py: Python to Scilab Bridge
==================================

.. image:: https://github.com/jeanclawd/scilab2py/actions/workflows/tests.yml/badge.svg?branch=modern
    :target: https://github.com/jeanclawd/scilab2py/actions/workflows/tests.yml

.. image:: https://github.com/codespaces/badge.svg
    :target: https://codespaces.new/jeanclawd/scilab2py?quickstart=1

.. note::

   This is a revival fork of `blink1073/scilab2py <https://github.com/blink1073/scilab2py>`_,
   which was archived in 2020. It targets Python 3.11+ and Scilab 2024+.
   The roadmap is tracked in the `issues <https://github.com/jeanclawd/scilab2py/issues>`_.

Scilab2Py is a means to seamlessly call Scilab functions and scripts from Python.
It manages the Scilab session for you, sharing data behind the scenes using
MAT files.  Usage is as simple as:

.. code-block:: python

    >>> sci = scilab2py.Scilab2Py()
    >>> x = sci.zeros(3,3)
    >>> print(x, x.dtype)
    [[0. 0. 0.]
     [0. 0. 0.]
     [0. 0. 0.]] float64
    ...


Features
--------

- Supports most Scilab datatypes and most Python datatypes and Numpy dtypes.
- Provides ScilabMagic_ for IPython, including inline plotting in notebooks.
- Supports cell arrays and structs with arbitrary nesting.
- Supports sparse matrices.
- Builds methods on the fly linked to Scilab commands (e.g. `zeros` above).
- Nargout is automatically inferred by the number of return variables.
- Thread-safety: each Scilab2Py object uses an independent Scilab session.
- Can be used as a context manager.
- Supports Unicode characters.
- Supports logging of session commands.
- Optional timeout command parameter to prevent runaway Scilab sessions.


.. _ScilabMagic: http://nbviewer.ipython.org/github/blink1073/scilab2py/blob/master/example/scilabmagic_extension.ipynb?create=1


Installation
------------
You need Scilab_ 2024 or newer. Either the full build (``scilab``) or the
CLI-only build (``scilab-cli``, e.g. ``apt install scilab-cli`` on
Debian/Ubuntu) works. Scilab2Py looks for it in this order:

1. the ``SCILAB_EXECUTABLE`` environment variable (full path),
2. ``scilab`` then ``scilab-cli`` on the ``PATH``,
3. ``$SCILAB_HOME/bin``.

Install from this fork:

.. code-block:: bash

    $ pip install git+https://github.com/jeanclawd/scilab2py@modern

Development
-----------

.. code-block:: bash

    $ uv sync --group dev
    $ uv run pytest

Codespace / dev container (no local Scilab)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``.devcontainer/`` gives a ready environment with the official Scilab 2027 release
in ``/opt/scilab``, Python 3.12, uv, JupyterLab with the Scilab kernel, and a
light desktop in the browser for the Scilab GUI, Xcos and plot windows. Open it
with the *Open in GitHub Codespaces* badge above, or locally with VS Code's
*Dev Containers: Reopen in Container*. Once it is created:

- ``uv run pytest`` runs the full suite, plot tests included (they draw on the desktop).
- Port **6080** opens the desktop (noVNC, password ``vscode``). Run ``scilab`` or
  ``xcos`` from any VS Code terminal and the window appears there.
- ``uv run jupyter lab --ip=0.0.0.0 --no-browser`` serves JupyterLab on port **8888**,
  with a *Scilab* kernel and ``%load_ext scilab2py.ipython`` in Python notebooks.
  VS Code's own notebook editor sees both kernels too.
- The *Python: debug tests* launch config debugs a test from the Testing panel.

Change the Scilab release with the ``SCILAB_VERSION`` build argument in
``.devcontainer/devcontainer.json``. Use a 4-core machine or larger: Scilab's
Java startup is slow on 2 cores.

Changes from 0.6
----------------
- ``import scilab2py`` no longer starts Scilab. The shared ``scilab2py.scilab``
  session is created on first access.
- Python 2 and Scilab 5.x support has been dropped.
- Commands go to Scilab through a pty and a temporary script file, which fixes
  hangs with Scilab 2024's buffered pipes.

Documentation
-------------

Documentation is available online_.

For version information, see the Revision History_.

.. _online: http://blink1073.github.io/scilab2py
.. _Scilab: http://www.scilab.org/download/
.. _History: https://github.com/blink1073/scilab2py/blob/master/HISTORY.rst
