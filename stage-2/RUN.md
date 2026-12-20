# Run stage 2

Build and start (no manual setup; outbound network is not needed at run time):

```
docker build -t exposure-stage-2 .
docker run --rm --network none -e PORT=8080 exposure-stage-2
```

`--network none` proves the service needs no outbound network. To reach it from the host,
start it with a port mapping instead:

```
docker run -d --name exposure-2 -e PORT=8080 -p 8080:8080 exposure-stage-2
curl http://localhost:8080/health
```

The operations dashboard is then at `http://localhost:8080/dashboard` (it asks for the ops token).

State lives in `/data` inside the container (`DATA_DIR`) and survives `docker restart` and
`docker kill` followed by `docker start`.

Without Docker (Python 3.12 or newer, standard library only):

```
PORT=18080 DATA_DIR=./.data python -m app
```

Settings (environment): `PORT` (default 8080), `HOST` (default 0.0.0.0), `DATA_DIR`
(default /data).

Answer time under many connections, both optional: `WORKERS` (default 64: the threads that wait
for a connection from the start; more are started when more connections are open) and
`SWITCH_INTERVAL` (default 0.0005: the seconds a thread runs before another may take its turn).

Plan settings, all optional: `PLAN_POLICY` (default `ride`, the kept policy; `baseline` is the
starting policy of the text; `ahead` was the default before the stage 2 improvement step;
`group`, `wager`, `guard`, `gain`, `odds`, `spare`, `fade` are the other measured ways),
`PLAN_AHEAD_DAYS` (default 7), `PLAN_AHEAD_GAP` (default 2; 3 also looks at freezes ahead),
`PLAN_RIDE` (default `full`: free rides only in a plan that has no slot left; `always`: in every plan),
`PLAN_GUARD` (default 1.0, only for the way `guard`), `PLAN_VERSION` (default `newest`),
`PLAN_CLOCK_SHARE` (default 0.5: the share of the answer time after which a plan stops scoring
and finishes the quick way; 0 stops at once), `PLAN_TIME_LIMIT` (default 1.0 seconds).

The starting policy for comparison:

```
docker run --rm --network none -e PLAN_POLICY=baseline exposure-stage-2
```

Unit tests: `cd tests && python -m unittest discover -v`
