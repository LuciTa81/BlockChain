import socket
import json
import time
import random
import hashlib
from structures import Transaction
from ecdsa import SigningKey, SECP256k1, util

class UserProcess:
    def __init__(self, target_ports, num_assets=8):
        self.target_ports = target_ports
        self.num_assets = num_assets
        self.initial_users = [
            "e9873d79c6d87dc0fb6a5778633389f4453213303da61f20bd67fc233aa33262", 
        ]
        self.new_participants = []
        for _ in range(8):
            addr = hashlib.sha256(str(random.random()).encode()).hexdigest()
            self.new_participants.append(addr)
            
        self.sk = SigningKey.from_string(bytes.fromhex("6b911fd37cdf5c81d4c0adb1ab7fa822ed253ab0ad9aa18d77257c88b29b718e"), curve=SECP256k1)
        self.vk = self.sk.verifying_key
        self.pub_key_hex = self.vk.to_string().hex()

    def get_random_participant(self):
        pool = self.initial_users + self.new_participants
        return random.choice(pool)

    def create_random_tx(self):
        tx = Transaction()
        is_malicious = random.random() < 0.2
        asset_idx = random.randint(0, self.num_assets - 1)
        target_asset = f"Asset_{asset_idx}"
        input_txid = f"genesis_tx_id_{asset_idx}" 

        mode = "SPLIT" if random.random() < 0.5 else "MERGE"

        if mode == "SPLIT":
            tx.add_input(input_txid, 0, self.pub_key_hex, "")
            
            p1 = random.randint(10, 90)
            p2 = 100 - p1
            if is_malicious: p2 += 10 

            rec_A = self.get_random_participant()
            rec_B = self.get_random_participant()
            
            tx.add_output(target_asset, rec_A, p1)
            tx.add_output(target_asset, rec_B, p2)

        else:
            tx.add_input(f"fake_{target_asset}_A", 0, self.pub_key_hex, "")
            tx.add_input(f"fake_{target_asset}_B", 0, self.pub_key_hex, "")
            tx.add_input(f"fake_{target_asset}_C", 0, self.pub_key_hex, "")
            
            p1 = 150
            p2 = 150
            if is_malicious: p2 += 50

            rec_A = self.get_random_participant()
            rec_B = self.get_random_participant()
            
            tx.add_output(target_asset, rec_A, p1)
            tx.add_output(target_asset, rec_B, p2)

        tx_hash = tx.calculate_txid()
        for i in range(len(tx.inputs)):
            if not is_malicious:
                sig = self.sk.sign(bytes.fromhex(tx_hash), sigencode=util.sigencode_der)
                tx.inputs[i]['signature'] = sig.hex()
            else:
                tx.inputs[i]['signature'] = "deadbeef" * 8 

        return tx.to_dict()

    def send_tx(self):
        print(f"[User] 트랜잭션 생성 시작. 타겟 노드: {self.target_ports}")
        while True:
            try:
                tx_data = self.create_random_tx()
                msg = {"type": "TX", "data": tx_data}
                target_port = random.choice(self.target_ports)
                
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(2)
                    s.connect(('127.0.0.1', target_port))
                    s.sendall(json.dumps(msg).encode())
                    
                    outputs = tx_data['outputs']
                    p_sum = sum(out['portion'] for out in outputs)
                    in_count = len(tx_data['inputs'])
                    asset = outputs[0]['asset_id']
                    expected = 100 if in_count == 1 else 300
                    status = "불량(지분)" if p_sum != expected else "정상"
                    
                    print(f"[User] -> Node {target_port-5000} [{status}] {asset} Split:{p_sum}")
                    
            except Exception:
                pass

            time.sleep(2)

if __name__ == "__main__":
    import sys
    try:
        num_assets = int(sys.argv[-1])
        ports = [int(p) for p in sys.argv[1:-1]]
    except:
        num_assets = 8 
        ports = [5000]

    user = UserProcess(ports, num_assets)
    user.send_tx()