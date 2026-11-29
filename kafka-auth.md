# Kafka authentication

Use SASL/PLAIN over an encrypted network to protect credentials in transit.

## Input

To use the Kafka input adapter, set `OSPREY_INPUT_STREAM_SOURCE=plugin`.
Provide the username in `COMAIL_KAFKA_USERNAME` and the mounted file path in
`COMAIL_KAFKA_PASSWORD_FILE`.

Mount the password file in the worker container. It must contain one non-empty
UTF-8 line. The worker reads it at startup and strips one trailing LF or CRLF.
Incomplete or invalid credentials stop startup. If both variables are absent,
Osprey's built-in input handles the stream.

## Output

To use the authenticated Kafka producer, provide the same two credential
variables. Enable the adapter with `COMAIL_KAFKA_OUTPUT_SINK=true` and disable
the built-in producer with `OSPREY_KAFKA_OUTPUT_SINK=false`. This keeps one
producer running.

The adapter uses the existing Osprey topic, broker, and client ID settings.
If `COMAIL_KAFKA_OUTPUT_SINK` is unset, Osprey controls the output sinks.
