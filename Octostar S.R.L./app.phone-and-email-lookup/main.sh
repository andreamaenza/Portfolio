#!/bin/sh
apt-get update || echo "error apt-get update"
pip install -U "${OS_API_ENDPOINT}/api/octostar/meta/octostar-python-client.tar.gz"

streamlit run --server.port 8080 --server.address 0.0.0.0 --server.enableCORS true streamlit_app.py