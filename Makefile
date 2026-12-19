.PHONY: check simulate cascade plot

check:
	python3 scripts/check_matlab_outputs.py
	python3 scripts/check_rtl_static.py
	python3 tools/check_vectors.py

simulate:
	bash scripts/run_xrun.sh

cascade:
	bash scripts/run_xrun.sh --cascade

plot:
	python3 tools/plot_results.py
