# Docling sandbox

A local, CPU-only PDF ingestion stack: Docling extracts text and layout, a
Python API indexes the resulting Markdown in Elasticsearch, and Kibana lets
you explore it.

## Start

Install Docker with Compose, then run:

```sh
docker compose up --build -d
docker compose logs -f api
```

The first build downloads PyTorch and Docling dependencies. Docling also
downloads its layout model on first use, so the first conversion can take
several minutes and requires internet access. Allow at least 4 GB of memory
for Docker; more may be needed for larger PDFs. On Linux, Elasticsearch may
require `sudo sysctl -w vm.max_map_count=262144`.

The API is at <http://localhost:8000/docs>, Elasticsearch at
<http://localhost:9200>, and Kibana at <http://localhost:5601> (Kibana can
take a few minutes to start). The services listen on localhost only.
Elasticsearch security is disabled for this **local development sandbox**;
do not expose these services to an untrusted network.

## Ingest and search

Two text-based sample PDFs are in `samples/`. Upload either one, or your own
PDF (up to 25 MiB):

```sh
curl -F "file=@samples/project-brief.pdf" http://localhost:8000/documents
curl -F "file=@samples/meeting-notes.pdf" http://localhost:8000/documents
```

Each upload creates a document in the `documents` index and returns its
Elasticsearch ID. Search the extracted Markdown with:

```sh
curl -s http://localhost:9200/documents/_search \
  -H 'Content-Type: application/json' \
  -d '{"query":{"match":{"content":"solar"}}}'
```

In Kibana, create a data view for `documents` in Stack Management, then use
Discover to search `content` and inspect `filename`. Documents are indexed
with a refresh so they are immediately searchable.

The default Docling layout model runs on CPU using four threads. OCR and table
structure recognition are disabled to reduce resource use, so scanned PDFs
and complex tables are not well suited to this configuration. Uploaded PDFs
are temporary; only their extracted Markdown and filename are stored in
Elasticsearch. Re-uploading creates another document.

Stop with `docker compose down`; add `-v` to also delete the Elasticsearch
data and Docling model cache volumes.
