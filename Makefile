PYTHON ?= python3
export MPLCONFIGDIR ?= /tmp/matplotlib

.PHONY: download pipeline visuals notebooks test verify-sql dashboard clean all

download:
	$(PYTHON) scripts/download_data.py

pipeline:
	$(PYTHON) scripts/run_pipeline.py

visuals:
	$(PYTHON) scripts/build_visuals_and_demo.py

notebooks:
	$(PYTHON) scripts/build_notebooks.py

test:
	pytest -v

verify-sql:
	sqlite3 -header -column data/processed/rfm_verify.sqlite < sql/sqlite_verify/verify_rfm_sqlite.sql

dashboard:
	streamlit run dashboard/app.py

clean:
	find . -depth \( -name "__pycache__" -o -name ".pytest_cache" -o -name ".DS_Store" -o -name ".ipynb_checkpoints" \) -exec rm -rf {} +

all: pipeline visuals notebooks test verify-sql
