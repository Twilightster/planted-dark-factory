# Run stage 1

Build and start (no manual setup; outbound network is not needed at run time):

```
docker build -t exposure-stage-1 .
docker run --rm --network none -e PORT=8080 exposure-stage-1
```

`--network none` proves the service needs no outbound network. To reach it from the host,
start it with a port mapping instead:

```
docker run -d --name exposure-1 -e PORT=8080 -p 8080:8080 exposure-stage-1
curl http://localhost:8080/health
```

State lives in `/data` inside the container (`DATA_DIR`) and survives `docker restart` and
`docker kill` followed by `docker start`.

Without Docker (Python 3.12 or newer, standard library only):

```
PORT=18080 DATA_DIR=./.data python -m app
```

Settings (environment): `PORT` (default 8080), `HOST` (default 0.0.0.0), `DATA_DIR`
(default /data).

Unit tests: `cd tests && python -m unittest discover -v`
