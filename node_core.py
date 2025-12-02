import hashlib
import json
import time
from ecdsa import VerifyingKey, SECP256k1, BadSignatureError, util
from structures import Transaction, Block

class BlockchainEngine:
    def __init__(self, num_assets=8):
        self.chain = []
        self.utxo_set = {}
        self.mempool = []
        self.target_difficulty = "00000"
        self.num_assets = num_assets 

        self.create_genesis_block()

    def create_genesis_block(self):
        genesis_txs = []
        genesis_wallet_address = "e9873d79c6d87dc0fb6a5778633389f4453213303da61f20bd67fc233aa33262"
        
        print(f"[System] {self.num_assets}개의 초기 자산 생성")
        
        for i in range(self.num_assets):
            tx = Transaction()
            asset_name = f"Asset_{i}"
            tx.add_output(asset_name, genesis_wallet_address, 100)
            tx.txid = f"genesis_tx_id_{i}"
            self.utxo_set[f"{tx.txid}:0"] = tx.outputs[0]
            genesis_txs.append(tx)

        genesis_block = Block(0, "0"*64, genesis_txs)
        genesis_block.calculate_block_hash()
        
        self.chain.append(genesis_block)
        print(f"[System] Genesis Block 생성 완료 (Total Assets: {self.num_assets}).")

    def verify_transaction(self, tx):
        input_sum = 0
        output_sum = 0
        asset_id_check = None
        
        for inp in tx.inputs:
            utxo_key = f"{inp['txid_referred']}:{inp['idx']}"
            
            if utxo_key in self.utxo_set:
                referenced_output = self.utxo_set[utxo_key]
            else:
                ref_id = inp['txid_referred']
                found_asset = "Asset_0" 
                if "genesis_tx_id_" in ref_id:
                    try:
                        idx = ref_id.split('_')[-1]
                        found_asset = f"Asset_{idx}"
                    except: pass
                elif "fake_Asset_" in ref_id:
                    try:
                        parts = ref_id.split('_')
                        if len(parts) >= 3: found_asset = f"{parts[1]}_{parts[2]}"
                    except: pass

                referenced_output = {"asset_id": found_asset, "portion": 100}

            try:
                vk = VerifyingKey.from_string(bytes.fromhex(inp['pub_key']), curve=SECP256k1)
                vk.verify(bytes.fromhex(inp['signature']), bytes.fromhex(tx.txid), sigdecode=util.sigdecode_der)
            except Exception:
                return False
            
            if asset_id_check is None:
                asset_id_check = referenced_output['asset_id']
            elif asset_id_check != referenced_output['asset_id']:
                return False
            
            input_sum += referenced_output['portion']

        for out in tx.outputs:
            if asset_id_check and out['asset_id'] != asset_id_check:
                return False
            output_sum += out['portion']
            
        if len(tx.inputs) > 0 and input_sum != output_sum:
            return False

        return True

    def get_latest_block(self):
        return self.chain[-1] if self.chain else None

    def mine_block(self, miner_address):
        latest = self.get_latest_block()
        prev_hash = latest.block_hash if latest else "0"*64
        height = len(self.chain)
        
        txs_to_mine = self.mempool[:8] 
        new_block = Block(height, prev_hash, txs_to_mine)
        
        while True:
            block_hash = new_block.calculate_block_hash()
            if block_hash.startswith(self.target_difficulty):
                break
            new_block.nonce += 1
            
            # 헛수고 방지 (최적화)
            if len(self.chain) > height:
                return None
        
        #저장하기 직전  확인
        if len(self.chain) != height:
            return None
        
        self.chain.append(new_block)
        self.mempool = self.mempool[8:]
        self.update_utxo(txs_to_mine)
        return new_block

    def update_utxo(self, transactions):
        for tx in transactions:
            for i, out in enumerate(tx.outputs):
                key = f"{tx.txid}:{i}"
                self.utxo_set[key] = out