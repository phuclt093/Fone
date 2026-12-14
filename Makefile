.PHONY: test deb install-desktop clean

test:
	python3 -m py_compile fone fone_browser/*.py tests/*.py
	python3 -m unittest discover -s tests -v

deb:
	bash packaging/linux/build-deb.sh

install-desktop:
	bash packaging/linux/install-desktop.sh

clean:
	rm -rf build build-win dist
