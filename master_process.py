import socket
import json
import threading
import sys
import time

MASTER_PORT = 6000

def listen_for_reports():
    #성공 보고용
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(('127.0.0.1', MASTER_PORT))
            server.listen()
            
            while True:
                conn, addr = server.accept()
                with conn:
                    data = conn.recv(4096)
                    if data:
                        try:
                            msg = json.loads(data.decode())
                            if msg.get('type') == 'MINING_REPORT':
                                report = msg['data']
                                current_time = time.strftime("%H:%M:%S")
                                print(f"\n[알림] Block #{report['height']} mined by Node {report['node_id']} ({current_time})")
                                print(f"    - Hash: {report['hash'][:20]}...")
                                print(f"    - Tx Count: {report['tx_count']}")
                                print(">> ", end="", flush=True) 
                        except:
                            pass
    except Exception as e:
        print(f"[Error] 리스너 오류: {e}")

def request_to_node(port, command):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(5) 
            s.connect(('127.0.0.1', port))
            msg = {"type": "MASTER_CMD", "data": command}
            s.sendall(json.dumps(msg).encode())
            
            response = b""
            while True:
                chunk = s.recv(4096)
                if not chunk: break
                response += chunk
            
            print(response.decode())
            
    except ConnectionRefusedError:
        print(f" (Node at {port} is offline)")
    except Exception as e:
        print(f"\nError connecting to Node {port}: {e}")

if __name__ == "__main__":
    print("=== Master Process Started ===")
    print("Commands:")
    print("1. verify-transaction <NodeID>")
    print("2. snapshot daChain <ALL | NodeID>")
    print("3. trace <AssetID> <Count/ALL>")
    print("==============================")
    
    listener_thread = threading.Thread(target=listen_for_reports, daemon=True)
    listener_thread.start()
    
    while True:
        try:
            sys.stdout.write(">> ")
            sys.stdout.flush()
            
            cmd_line = sys.stdin.readline().strip().split()
            if not cmd_line: continue
            
            cmd = cmd_line[0]
            
            if cmd == "verify-transaction":
                if len(cmd_line) < 2:
                    print("사용법: verify-transaction <NodeID>")
                    continue
                request_to_node(5000 + int(cmd_line[1]), "verify-transaction")
                
            elif cmd == "snapshot":
                
                if len(cmd_line) >= 3 and cmd_line[1] == "daChain":
                    target = cmd_line[2]
                    
                    if target == "ALL":
                        print("\n=== Fetching Snapshots from ALL Nodes ===")
                
                        for i in range(10): 
                            port = 5000 + i
                            print(f"\n--- Requesting F{i} ---")
                            request_to_node(port, "snapshot")
                    else:
                    
                        try:
                            node_id = int(target)
                            request_to_node(5000 + node_id, "snapshot")
                        except:
                            print("Invalid Node ID")
                else:
                
                    if len(cmd_line) < 2:
                        print("사용법: snapshot daChain <ALL|NodeID>")
                        continue
                    try:
                        node_id = int(cmd_line[1])
                        request_to_node(5000 + node_id, "snapshot")
                    except:
                        print("사용법: snapshot daChain <ALL|NodeID>")
            elif cmd == "trace":
                if len(cmd_line) < 2:
                    print("사용법: trace <AssetID> [개수]")
                    continue
                asset = cmd_line[1]
                limit = cmd_line[2] if len(cmd_line) > 2 else "ALL"
                request_to_node(5000, f"trace {asset} {limit}")
                
            elif cmd == "exit":
                break

            else:
                print("Unknown command")
                
        except ValueError:
            print("숫자를 입력해주세요.")
        except Exception:
            pass