set -eu
root=$(mktemp -d "$HOME/harness-wsl.XXXXXXXX")
python3 -m venv "$root/python environment"
"$root/python environment/bin/python" -m pip install 'codex-harness[pwa]==0.3.3'
"$root/python environment/bin/python" -m pip uninstall -y pip
printf '%s\n' "$root/python environment/bin/python" > wsl-python.txt
printf '\nexport HARNESS_WSL_LOGIN=ready\n' >> ~/.bashrc
