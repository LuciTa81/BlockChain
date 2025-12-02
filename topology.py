import random

def is_connected(graph, num_nodes):
    #BFS
    if num_nodes == 0: return True
    start_node = 0
    visited = {start_node}
    queue = [start_node]

    while queue:
        node = queue.pop(0)
        for neighbor in graph.get(node, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    
    return len(visited) == num_nodes

def generate_topology(num_nodes, threshold=0.4):
    while True:
        graph = {i: set() for i in range(num_nodes)}
        for i in range(num_nodes):
            for j in range(i + 1, num_nodes):
                if random.random() <= threshold:
                    graph[i].add(j)
                    graph[j].add(i)
        
        if is_connected(graph, num_nodes):
            return {k: list(v) for k, v in graph.items()}

if __name__ == "__main__":
    print(generate_topology(10))