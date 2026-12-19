#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
ORG="/O=Universidade de Aveiro"

# p-256 keys so every signature in the project is ecdsa-sha256
new_key() {
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$1.key"
    chmod 600 "$1.key"
}

# issue a cert for $1 signed by the root ca
issue() {
    local name=$1 cn=$2 days=$3 ext=$4
    new_key "$name"
    openssl req -new -key "$name.key" -subj "$ORG/CN=$cn" -out "$name.csr"
    openssl x509 -req -in "$name.csr" -CA ca.pem -CAkey ca.key -CAcreateserial \
        -days "$days" -sha256 -extfile ext.cnf -extensions "$ext" -out "$name.pem"
    rm "$name.csr"
}

# regenerating breaks every token issued before so only do it on purpose
rm -f ./*.pem ./*.key ca.srl

new_key ca
openssl req -new -key ca.key -subj "$ORG/CN=AC Project Root CA" -out ca.csr
openssl x509 -req -in ca.csr -signkey ca.key -days 365 -sha256 \
    -extfile ext.cnf -extensions ca_ext -out ca.pem
rm ca.csr

# short tsa validity so we can show expiry being covered by the ledger
issue tsa "AC Project TSA" 30 tsa_ext
issue signer "Rafael Ferreira" 60 signer_ext
issue ledger localhost 365 ledger_ext

for c in tsa signer ledger; do
    openssl verify -CAfile ca.pem "$c.pem"
done
