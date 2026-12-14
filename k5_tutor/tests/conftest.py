"""The unit tests exercise the generator, the scorer and the rewrite plumbing on the seed drafts, so they do
not depend on a model run. test_rewrite.py covers building from rewritten text."""

import os

os.environ.setdefault("K5_TEXT", "seed")
