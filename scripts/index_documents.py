"""Index Reuters locally. Existing indices require --rebuild."""

import argparse

from elasticsearch import Elasticsearch

from src.indexing import index_articles

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", default="reuters21578")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--bulk-size", type=int, default=500)
    parser.add_argument("--embedding-batch-size", type=int, default=8)
    with Elasticsearch("http://127.0.0.1:9200", request_timeout=120) as es:
        index_articles(es, **vars(parser.parse_args()))
