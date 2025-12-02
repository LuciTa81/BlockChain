import sys
import subprocess
import time
from topology import generate_topology

CURRENT_NODE_COUNT = 4
NUM_ASSETS = 8

def run_command_in_new_window(command):
    if sys.platform == 'win32':
        subprocess.Popen(f'start cmd /k "{command}"', shell=True)
    else:
        subprocess.Popen(command.split())

def main():
    global CURRENT_NODE_COUNT, NUM_ASSETS
    print("=== daChain Launcher ===")
    print("1. initiate daChain <N>")
    print("2. initiate fullNodes <L>")
    print("3. run userProcess")
    print("4. run masterProcess")

    while True:
        try:
            user_input = input("\n>> ").strip()
            if user_input.startswith("initiate daChain"):
                try: NUM_ASSETS = int(user_input.split()[-1]); print(f"Set Assets: {NUM_ASSETS}")
                except: pass
            elif user_input.startswith("initiate fullNodes"):
                try: L = int(user_input.split()[-1])
                except: L = 10
                CURRENT_NODE_COUNT = L
                network_map = generate_topology(L)
                for i in range(L):
                    peers = [str(5000 + p) for p in network_map[i]]
                    cmd = f"python node_net.py {i} {5000+i} {NUM_ASSETS} {' '.join(peers)}"
                    run_command_in_new_window(cmd); time.sleep(0.5)
            elif user_input == "run userProcess":
                ports = [str(5000 + i) for i in range(CURRENT_NODE_COUNT)]
                cmd = f"python user_process.py {' '.join(ports)} {NUM_ASSETS}"
                run_command_in_new_window(cmd)
            elif user_input == "run masterProcess":
                run_command_in_new_window("python master_process.py")
            elif user_input == "exit": break
        except: pass

if __name__ == "__main__":
    main()