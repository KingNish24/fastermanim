"""Check that networkx is not eagerly imported."""
import sys

# Clear manim modules that may be cached
for mod in list(sys.modules.keys()):
    if "manim" in mod or "networkx" in mod:
        del sys.modules[mod]

# Import the graph module
import manim.mobject.graph  # noqa: F401

has_nx = "networkx" in sys.modules
print(f"networkx in sys.modules after graph import: {has_nx}")

# Now trigger lazy import
nx = manim.mobject.graph._lazy_nx()
print(f"networkx in sys.modules after _lazy_nx(): {'networkx' in sys.modules}")
print(f"Graph() test: {manim.mobject.graph.Graph._empty_networkx_graph()}")
