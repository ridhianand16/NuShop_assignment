.PHONY: eval

eval:
	python3 -m eval.run_tests
	python3 -m eval.run_tests eval/generated_queries.json
	python3 -m eval.metrics
