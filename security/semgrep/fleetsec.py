import httpx2

# ruleid: fleetsec-require-tls-verification
httpx2.AsyncClient(trust_env=False, verify=False, timeout=5)

# ruleid: fleetsec-require-tls-verification
httpx2.Client(verify=False)

# ok: fleetsec-require-tls-verification
httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=5)

# ok: fleetsec-require-tls-verification
httpx2.Client(verify=True)

# ruleid: fleetsec-no-print
print("demo")

# ok: fleetsec-no-print
logger.info("demo")
