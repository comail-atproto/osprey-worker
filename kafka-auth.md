# Kafka authentication

Run SASL/PLAIN over an encrypted network to protect credentials in transit.

## Input

Set `OSPREY_INPUT_STREAM_SOURCE=plugin`, `COMAIL_KAFKA_USERNAME`, and `COMAIL_KAFKA_PASSWORD_FILE` (a mounted container file with one non-empty UTF-8 line; startup strips one trailing LF or CRLF and fails on partial or invalid credentials). When both credential variables are unset, Osprey's built-in input handles the stream.

## Output

Provide the same credential variables, set `COMAIL_KAFKA_OUTPUT_SINK=true`, and set `OSPREY_KAFKA_OUTPUT_SINK=false` so only the authenticated producer runs. The adapter reuses Osprey's topic, broker, and client ID settings. Leave `COMAIL_KAFKA_OUTPUT_SINK` unset to keep Osprey's default output sinks.
