"""Entry point used by PyInstaller and for running from source: python run_creativeboard.py"""
import sys

from creativeboard.app import main

if __name__ == "__main__":
    sys.exit(main())
