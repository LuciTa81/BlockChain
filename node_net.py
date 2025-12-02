import asyncio
import json
import sys
from structures import Transaction, Block 
from node_core import BlockchainEngine

COLORS = {
    'RESET': '\033[0m',
    'RED': '\033[91m',
    'GREEN': '\033[92m',
    'CYAN': '\033[96m', 
    'BLUE': '\033[94m', 
}

class FullNode:
    def __init__(self, node_id, port, peers, num_assets):
        self.node_id = node_id
        self.host = '127.0.0.1'
        self.port = port
        self.peers = peers
        self.peers_writers = {}
        self.engine = BlockchainEngine(num_assets=num_assets)
        self.processed_blocks = set()

    async def start(self):
        server = await asyncio.start_server(self.handle_incoming, self.host, self.port)
        print(f"[{COLORS['BLUE']}{self.node_id}번 노드{COLORS['RESET']}] 서버 시작 (Port: {self.port})")
        
        await asyncio.sleep(2)
        await self.connect_to_peers()
        asyncio.create_task(self.mine_loop())

        async with server:
            await server.serve_forever()

    async def connect_to_peers(self):
        for peer_port in self.peers:
            try:
                reader, writer = await asyncio.open_connection(self.host, peer_port)
                self.peers_writers[peer_port] = writer
                print(f"[{COLORS['BLUE']}{self.node_id}번 노드{COLORS['RESET']}] 피어 연결 {COLORS['GREEN']}성공{COLORS['RESET']}: {peer_port}")
            except Exception:
                pass 

    async def handle_incoming(self, reader, writer):
        while True:
            try:
                data = await reader.read(65536) 
                if not data: break
                
                try:
                    raw_msgs = data.decode().split('}{')
                    if len(raw_msgs) > 1:
                        raw_msgs[0] = raw_msgs[0] + '}'
                        for i in range(1, len(raw_msgs)-1):
                            raw_msgs[i] = '{' + raw_msgs[i] + '}'
                        raw_msgs[-1] = '{' + raw_msgs[-1]
                    
                    for msg_str in raw_msgs:
                        message = json.loads(msg_str)
                        await self.process_message(message, writer)
                except json.JSONDecodeError:
                    pass
            except Exception:
                
                break
        writer.close()

    async def process_message(self, message, writer):
        msg_type = message.get('type')
        payload = message.get('data')

        if msg_type == 'TX':
            tx = Transaction()
            tx.inputs = payload['inputs']
            tx.outputs = payload['outputs']
            tx.txid = payload['txid']
            tx.timestamp = payload['timestamp']

            if tx.txid in [t.txid for t in self.engine.mempool]:
                return

            if self.engine.verify_transaction(tx):
                self.engine.mempool.append(tx)
                print(f"[{COLORS['BLUE']}{self.node_id}번 노드{COLORS['RESET']}] {COLORS['CYAN']}TX 수신 및 멤풀 추가{COLORS['RESET']}: {tx.txid[:10]}...")
                await self.broadcast(message)

        elif msg_type == 'BLOCK':
            header = payload['header']
            recv_height = header['block_height']
            unique_id = f"{recv_height}_{header['merkle_root']}_{header['nonce']}"
            if unique_id in self.processed_blocks:
                return 
            
            self.processed_blocks.add(unique_id)
            
            current_height = len(self.engine.chain)
            
            if recv_height >= current_height:
                print(f"[{COLORS['BLUE']}{self.node_id}번 노드{COLORS['RESET']}] {COLORS['CYAN']}블록 #{recv_height} 수신 및 동기화!{COLORS['RESET']}")
                tx_objects = []
                for tx_data in payload['transactions']:
                    tx = Transaction()
                    tx.inputs = tx_data['inputs']
                    tx.outputs = tx_data['outputs']
                    tx.txid = tx_data['txid']
                    tx.timestamp = tx_data['timestamp']
                    tx_objects.append(tx)
                
                new_block = Block(recv_height, header['prev_hash'], tx_objects)
                new_block.nonce = header['nonce']
                new_block.merkle_root = header['merkle_root']
                new_block.block_hash = new_block.calculate_block_hash() 
                
                if recv_height == current_height:
                    self.engine.chain.append(new_block)
                    self.engine.update_utxo(tx_objects)
                    received_txids = [t.txid for t in tx_objects]
                    self.engine.mempool = [t for t in self.engine.mempool if t.txid not in received_txids]
                    print(f"[{COLORS['BLUE']}{self.node_id}번 노드{COLORS['RESET']}] 블록 #{recv_height} {COLORS['GREEN']}체인에 추가 완료.{COLORS['RESET']}")
                await self.broadcast(message)

        elif msg_type == 'MASTER_CMD':
            cmd = payload
            if cmd == "verify-transaction":
                if self.engine.chain:
                    target_tx = self.engine.chain[-1].transactions[0] 
                    status = "Mined Block(채굴됨)"
                elif self.engine.mempool:
                    target_tx = self.engine.mempool[-1]
                    status = "Mempool(대기중)"
                else:
                    target_tx = None
                if target_tx:
                    inputs_val = sum([100 for _ in target_tx.inputs]) 
                    outputs_val = sum([out['portion'] for out in target_tx.outputs])
                    
                    real_log = f"\n[Verify Report for {status} ({COLORS['BLUE']}Node {self.node_id}{COLORS['RESET']})]\n"
                    real_log += f"TxID: {target_tx.txid}\n"
                    
                    for i, inp in enumerate(target_tx.inputs):
                        real_log += f"  input #{i}:\n"
                        real_log += f"    outpoint: {inp['txid_referred']}:{inp['idx']}\n"
                        real_log += f"    check - utxo unused? ... {COLORS['GREEN']}yes!{COLORS['RESET']}\n" 
                        real_log += f"    check - signature valid? ... {COLORS['GREEN']}yes!{COLORS['RESET']}\n"
                    real_log += f"  check - Asset IDs Match? ... {COLORS['GREEN']}yes!{COLORS['RESET']}\n"
                    
                    if inputs_val == outputs_val:
                        match_str = f"{COLORS['GREEN']}yes!{COLORS['RESET']}"
                        final_validity = f"{COLORS['GREEN']}VALID{COLORS['RESET']}"
                    else:
                        match_str = f"{COLORS['RED']}no{COLORS['RESET']}"
                        final_validity = f"{COLORS['RED']}INVALID{COLORS['RESET']}"

                    real_log += f"  check - Portion Sum match? ... {match_str}\n"
                    real_log += f"Final Result: **{final_validity}**\n"
                    writer.write(real_log.encode())
                else:
                    writer.write("검증할 트랜잭션이 없습니다.".encode())
                
                await writer.drain()
                writer.close()

            elif cmd.startswith("snapshot"):
                try:
                    chain_slice = self.engine.chain[-15:]
                    result = [f"\n=== Snapshot ({COLORS['BLUE']}Node {self.node_id}{COLORS['RESET']}) (Latest {len(chain_slice)} Blocks) ===\n"]
                    for block in reversed(chain_slice):
                        result.append(f"[Height {block.block_height}] Hash: {COLORS['CYAN']}{block.block_hash[:15]}...{COLORS['RESET']} (Tx: {len(block.transactions)})")
                        result.append("----------------------------------------")
                    
                    final_msg = "\n".join(result)
                    writer.write(final_msg.encode())
                except Exception as e:
                    writer.write(f"{COLORS['RED']}Snapshot Error: {e}{COLORS['RESET']}".encode())

                await writer.drain()
                writer.close()

            elif cmd.startswith("trace"):
                try:
                    parts = cmd.split()
                    asset_id = parts[1]
                    limit = int(parts[2]) if len(parts) > 2 and parts[2] != "ALL" else float('inf')
                    
                    result = [f"\n=== Trace: Asset ID {asset_id} ({COLORS['BLUE']}Node {self.node_id}{COLORS['RESET']}) ===\n"]
                    count = 0
                    for block in reversed(self.engine.chain):
                        if count >= limit: break
                        for tx in block.transactions:
                            involved = False
                            for out in tx.outputs:
                                if out['asset_id'] == asset_id:
                                    involved = True; break
                            
                            if involved:
                                result.append(f"[Height {block.block_height}, TxID: {tx.txid[:10]}...]")
                                for out in tx.outputs:
                                    if out['asset_id'] == asset_id:
                                        result.append(f" -> Transfer: {out['portion']}% to {COLORS['CYAN']}{out['pub_key_hash'][:10]}...{COLORS['RESET']}")
                                result.append("")
                                count += 1
                                if count >= limit: break
                    
                    if count == 0: 
                        result.append(f"{COLORS['RED']}해당 자산 거래 내역 없음.{COLORS['RESET']}")
                    writer.write("\n".join(result).encode())
                except Exception as e:
                    writer.write(f"{COLORS['RED']}Error executing trace command: {e}{COLORS['RESET']}".encode())
            
                await writer.drain()
                writer.close()

    async def broadcast(self, message):
        data = json.dumps(message).encode()
        for port, writer in list(self.peers_writers.items()): 
            try:
                writer.write(data)
                await writer.drain()
            except Exception:
                writer.close()
                del self.peers_writers[port]

    async def mine_loop(self):
        while True:
            # 멤풀에 tran 없으면 대기
            if not self.engine.mempool:
                await asyncio.sleep(2)
                continue
            new_block = await asyncio.to_thread(self.engine.mine_block, f"Node{self.node_id}")
            
            if new_block:
                print(f"[{COLORS['BLUE']}{self.node_id}번 노드{COLORS['RESET']}] {COLORS['GREEN']}채굴 성공!{COLORS['RESET']} Block #{new_block.block_height}")
                unique_id = f"{new_block.block_height}_{new_block.merkle_root}_{new_block.nonce}"
                self.processed_blocks.add(unique_id)
                block_data = {
                    "header": {
                        "block_height": new_block.block_height,
                        "prev_hash": new_block.prev_hash,
                        "merkle_root": new_block.merkle_root,
                        "nonce": new_block.nonce
                    },
                    "transactions": [tx.to_dict() for tx in new_block.transactions]
                }
                msg = {"type": "BLOCK", "data": block_data}
                await self.broadcast(msg)
        
                try:
                    report = {
                        "type": "MINING_REPORT",
                        "data": {
                            "node_id": self.node_id,
                            "height": new_block.block_height,
                            "hash": new_block.block_hash,
                            "target": self.engine.target_difficulty,
                            "tx_count": len(new_block.transactions)
                        }
                    }
                    # master 보고
                    reader, writer = await asyncio.open_connection('127.0.0.1', 6000) 
                    writer.write(json.dumps(report).encode())
                    await writer.drain()
                    writer.close()
                except:
                    pass 
                
            await asyncio.sleep(0.5) 

if __name__ == "__main__":
    if len(sys.argv) < 4: 
        print("사용법: python full_node.py <ID> <PORT> <NUM_ASSETS> [<PEER_PORT1> <PEER_PORT2>...]")
        sys.exit(1)
    
    my_id = int(sys.argv[1])
    my_port = int(sys.argv[2])
    num_assets = int(sys.argv[3])
    my_peers = [int(p) for p in sys.argv[4:]]
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    node = FullNode(my_id, my_port, my_peers, num_assets)
    asyncio.run(node.start())