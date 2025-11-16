# buat virtualenv (opsional tapi direkomendasikan)
python3 -m venv venv
source venv/bin/activate

# install playwright
pip install playwright bs4

# install request
pip install requests

# download browser binaries (wajib)
python -m playwright install --with-deps
