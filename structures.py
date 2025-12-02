import hashlib
import json
import time
import math 

class Transaction:
    def __init__(self):
        self.inputs = []
        self.outputs = []
        self.timestamp = time.time()
        self.txid = None

    def add_input(self, txid_referred, idx, pub_key, signature):
        self.inputs.append({
            "txid_referred": txid_referred,
            "idx": idx,
            "pub_key": pub_key,
            "signature": signature
        })

    def add_output(self, asset_id, pub_key_hash, portion):
        self.outputs.append({
            "asset_id": asset_id,
            "pub_key_hash": pub_key_hash,
            "portion": portion
        })

    def calculate_txid(self):
        tx_content = {
            "inputs": self.inputs,
            "outputs": self.outputs,
            "timestamp": self.timestamp
        }
        tx_string = json.dumps(tx_content, sort_keys=True).encode()
        self.txid = hashlib.sha256(tx_string).hexdigest()
        return self.txid

    def to_dict(self):
        return {
            "txid": self.txid,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "timestamp": self.timestamp
        }

class Block:
    def __init__(self, block_height, prev_hash, transactions):
        self.block_height = block_height
        self.prev_hash = prev_hash
        self.transactions = transactions
        self.nonce = 0
        self.merkle_root = self.calculate_merkle_root()
        self.block_hash = None

    def calculate_merkle_root(self):
        tx_hashes = [tx.txid for tx in self.transactions]
        
        if not tx_hashes:
            return "0" * 64
        count = len(tx_hashes)
        if count == 1:
            next_power_of_2 = 1
        else:
            next_power_of_2 = 2 ** math.ceil(math.log2(count))

        # 더미채우기
        while len(tx_hashes) < next_power_of_2:
            tx_hashes.append("0" * 64)

        current_level = tx_hashes

        while len(current_level) > 1:
            next_level = []
            
            for i in range(0, len(current_level), 2):
                left = current_level[i]
                right = current_level[i+1]
                
                combined = (left + right).encode()
                new_hash = hashlib.sha256(combined).hexdigest()
                next_level.append(new_hash)
            
            current_level = next_level

        return current_level[0]

    def calculate_block_hash(self):
        header = {
            "block_height": self.block_height,
            "prev_hash": self.prev_hash,
            "nonce": self.nonce,
            "merkle_root": self.merkle_root
        }
        header_string = json.dumps(header, sort_keys=True).encode()
        self.block_hash = hashlib.sha256(header_string).hexdigest()
        return self.block_hash