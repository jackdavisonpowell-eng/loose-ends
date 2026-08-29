PREFIX ?= $(HOME)/.local
BINDIR ?= $(PREFIX)/bin

.PHONY: test install uninstall lint

test:
	python3 -m unittest -v test_loose_ends

install:
	install -d $(BINDIR)
	install -m755 loose-ends $(BINDIR)/loose-ends
	@echo "installed $(BINDIR)/loose-ends"
	@command -v loose-ends >/dev/null || echo "note: $(BINDIR) is not on your PATH"

uninstall:
	rm -f $(BINDIR)/loose-ends

lint:
	python3 -m py_compile loose-ends test_loose_ends.py
