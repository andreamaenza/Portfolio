#!/bin/sh
. ./build.sh
pip install "${OS_API_ENDPOINT}/api/octostar/meta/octostar-python-client.tar.gz"

streamlit run --server.port 8080 --server.address 0.0.0.0 --server.enableCORS true streamlit_app.py
