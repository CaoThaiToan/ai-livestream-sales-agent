"""Build a verified local graph; successful build does not assert human review."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent.knowledge_graph import GraphValidationError, build_graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', type=Path, required=True)
    parser.add_argument('--artifact-root', type=Path, required=True)
    parser.add_argument('--source-root', type=Path)
    parser.add_argument('--transport-mode', choices=('strict','lf_equivalent'), default='strict')
    parser.add_argument('--profile', choices=('generic','current_catalog'), default='generic')
    args = parser.parse_args()
    try:
        graph = build_graph(args.pack,args.artifact_root,source_root=args.source_root,transport_mode=args.transport_mode,profile=args.profile)
    except GraphValidationError as exc:
        parser.exit(2,'graph build rejected: '+str(exc)+'\n')
    print(json.dumps({'graph_version':graph.graph_version,'artifact_dir':str(args.artifact_root/graph.graph_version),
                      'review_status':graph.manifest['review_status']},ensure_ascii=False))


if __name__ == '__main__': main()
