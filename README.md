# Maya Allan public website localization

Cloud CPU translation pilot for already-published pages of https://www.mayaallan.com.
Only source fields independently verified against live, sitemap-listed public pages are included. No private repository checkout, credentials, unpublished work, manuscripts or paid book text. All generated text is **unreviewed draft**, not website publication.

The initial lightweight MIT-licensed M2M100 model executed successfully but failed the original site's quality and terminology checks. Its rejected output is kept separate from candidates, and it will not be used to publish content. The default workflow now uses the Apache 2.0 licensed Tencent Hy-MT2-7B model (Q4_K_M GGUF, the model already benchmarked in the author site's existing translation pipeline), with a checksum-verified llama.cpp CPU release and the same public inputs. The original site must still validate exact fingerprints, field structure, language and meaning before any import.

The standard GitHub-hosted public runner is used. No paid model APIs, larger runners, Actions cache, or artifact upload.
