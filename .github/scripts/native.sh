set -eu
wheel=(dist/*.whl)
python -m pip download --no-deps --only-binary=:all: --dest installer-dependencies pip==26.3.1
pip_wheel=(installer-dependencies/pip-*.whl)
python installers/build.py --wheel "${wheel[0]}" --pip-wheel "${pip_wheel[0]}" --platform payload --output native-dist
if [ "$INSTALLER_PLATFORM" != payload ]; then
  python installers/build.py --wheel "${wheel[0]}" --pip-wheel "${pip_wheel[0]}" --platform "$INSTALLER_PLATFORM" --output native-dist
fi
