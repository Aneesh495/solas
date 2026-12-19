# Solas container previews

Use the **Solas container package** workflow on the default branch. It has three
explicit operations:

1. **dry-run** builds the image and checks its default command, local health
   endpoint and unprivileged runtime user. It does not touch a registry.
2. **publish-preview** builds and repeats the runtime check before uploading
   to GitHub Container Registry. It uses the repository's workflow token
   with package-write permission. The preview tag includes the project version,
   workflow run ID and attempt. The run summary records the exact commit and
   registry digest. It does not update a floating `latest` tag.
3. For a new package, use its GitHub package settings to set the intended
   visibility. Then run **verify-public** with the full digest. That starts
   on a clean runner, uses no registry credentials, pulls only that digest,
   verifies its source label and runs the same runtime smoke. Do not advertise
   a package as public until this succeeds.

This verifies the default HTTP runtime and packaging path, not an internet-facing
deployment or WebRTC client interoperability. The first previews target Linux
x86-64, the runner architecture used to build and test them.
