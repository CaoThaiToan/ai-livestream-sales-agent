"""Offline exact graph pin load; no provider construction or calls."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from agent.knowledge_graph import load_graph
artifact, source, version = sys.argv[1:]
g = load_graph(artifact, source_root=source, expected_graph_version=version)
hashes = {sid: {key: src[key] for key in ('raw_sha256','lf_sha256')} for sid,src in g.sources.items()}
os.environ.update(AGENT_RETRIEVAL_MODE='graph', AGENT_GRAPH_ARTIFACT_DIR=artifact, AGENT_GRAPH_SOURCE_ROOT=source, AGENT_GRAPH_VERSION=version, AGENT_GRAPH_SOURCE_HASHES=json.dumps(hashes))
from agent.service import _runtime_graph
pinned = _runtime_graph()
assert pinned.graph_version == version
print(json.dumps(dict(graph_version=version,nodes=len(pinned.entities),facts=len(pinned.facts),source_hashes=hashes),sort_keys=True))
