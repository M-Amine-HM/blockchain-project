"""
Start the whole network: one node per actor, each in its own console window (Windows).

    python start_network.py            # start the 5 nodes (keeps the saved blockchains)
    python start_network.py --fresh    # start from an empty blockchain
    python start_network.py --open     # also open the 5 web pages in the browser

To stop one node: close its window (or Ctrl+C in it).
To restart it:    python node.py --actor <actor>
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import webbrowser

from config import ACTORS, DATA_DIR, HERE, address_of, name_of
from crypto_utils import create_keys, has_keys


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fresh", action="store_true", help="delete the saved blockchains first")
    parser.add_argument("--open", action="store_true", help="open the web interfaces in the browser")
    args = parser.parse_args()

    # 1. Every actor gets an RSA key pair (the public keys form the public key directory)
    for actor in ACTORS:
        if not has_keys(actor):
            create_keys(actor)
            print(f"created the RSA key pair of {name_of(actor)}: keys/{actor}_private.pem, keys/{actor}_public.pem")

    if args.fresh and DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
        print("deleted the saved blockchains (data/)")

    # 2. One process per node
    processes = []
    for actor in ACTORS:
        command = [sys.executable, "node.py", "--actor", actor]
        if os.name == "nt":
            processes.append(subprocess.Popen(command, cwd=HERE, creationflags=subprocess.CREATE_NEW_CONSOLE))
        else:
            processes.append(subprocess.Popen(command, cwd=HERE))
        print(f"node of {name_of(actor):16} {address_of(actor)}/")

    if args.open:
        time.sleep(2)
        for actor in ACTORS:
            webbrowser.open(address_of(actor) + "/")

    if os.name == "nt":
        print("\nEach node runs in its own window: close a window to stop that node.")
    else:
        print("\nPress Ctrl+C to stop every node.")
        try:
            for process in processes:
                process.wait()
        except KeyboardInterrupt:
            for process in processes:
                process.terminate()


if __name__ == "__main__":
    main()
