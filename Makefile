PYTHON ?= python3

.PHONY: test test-e2e clean

test:
	$(PYTHON) tests/run_tests.py

test-e2e:
	bash tests/test_linux_e2e.sh

clean:
	find . -name '__pycache__' -type d -exec rm -rf {} +
	rm -f *.s *.o *.ll *.ssa
