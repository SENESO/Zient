"""Load a stylesheet into GTK's own parser and print every error, with position."""
import sys
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gio

path = sys.argv[1]
provider = Gtk.CssProvider()
errors = []
provider.connect("parsing-error", lambda p, section, error: errors.append((section, error)))
provider.load_from_file(Gio.File.new_for_path(path))
for section, error in errors:
    start = section.get_start_location()
    print("%s:%d:%d: %s" % (path, start.lines + 1, start.line_chars + 1, error.message))
print("ERRORS %d" % len(errors))
