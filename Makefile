.PHONY: run test docker-run

run:
	python3 -m src.cli --input data/sample_requests.jsonl

test:
	python3 -m unittest discover -s tests -v

docker-run:
	docker build -t yubi-bond-engine:local . && docker run --rm yubi-bond-engine:local
