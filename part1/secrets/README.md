# Build secret exercise

Generate a local synthetic value before running the two lab Dockerfiles:

```bash
printf 'hw2-local-%s\n' "$(openssl rand -hex 12)" > secret.txt
docker build -f Dockerfile.leaky -t secret-leaky .
docker build --no-cache -f Dockerfile.secret --secret id=demo,src=secret.txt -t secret-safe .
```

Run this from `part1/secrets/`. The exercise compares Docker layers built using
a disposable value. Git ignores the generated file.
