#!/bin/sh
apt-get update
apt-get install -y nginx=1.22.1-9
apt-get install -y ffmpeg=7:5.1.5-0+deb12u1
pip install -r requirements.txt