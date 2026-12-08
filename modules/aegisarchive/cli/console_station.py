"""Start the existing station as a headless service for an installed console."""
import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--data-root')
    selected, remaining = parser.parse_known_args()
    from . import launch

    if '-h' in remaining or '--help' in remaining:
        print('Installed headless station: --data-root is required; no browser is opened.')
        launch.main()
        return 0
    if not selected.data_root:
        print('The installed station requires --data-root outside the installation.', file=sys.stderr)
        return 2
    if '--verify' in remaining:
        print('The portable bundle --verify option is not available for the installed wheel.', file=sys.stderr)
        return 2
    data_root = Path(selected.data_root).resolve()
    installation = Path(__file__).resolve().parent.parent
    if data_root.is_relative_to(installation):
        print('Choose a data root outside the installation.', file=sys.stderr)
        return 2
    inputs = data_root / 'station-inputs'
    inputs.mkdir(parents=True, exist_ok=True)
    launch.WEB_DIR = str(inputs)
    if '--no-browser' not in sys.argv[1:]:
        sys.argv.append('--no-browser')
    print('Installed station is headless; it serves station APIs and selected inputs, not the GUI.', flush=True)
    launch.main()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
