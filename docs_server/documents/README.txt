Put the rules/instructions PDFs here and add one row per PDF to catalogue.csv. The index is rebuilt automatically on the next start.

The five Ministry of Local Government regulations are downloaded (and catalogued and indexed) with:
    python -m scripts.download_documents
(Docker: docker compose run --rm app python -m scripts.download_documents)
