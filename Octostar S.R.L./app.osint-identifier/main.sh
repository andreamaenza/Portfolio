#!/bin/sh
. ./build.sh
pip install "${OS_API_ENDPOINT}/api/octostar/meta/octostar-python-client.tar.gz"
export INDEX_API_ENDPOINT=NOVAR

streamlit run --server.port 8501 --server.address 127.0.0.1 --server.enableCORS true streamlit_app.py &
python fastapi_app.py &
nginx -g 'daemon off;' -c $(pwd)/nginx.conf