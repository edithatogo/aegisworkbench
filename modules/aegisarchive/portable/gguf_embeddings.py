"""Local BGE GGUF embeddings through a managed loopback llama.cpp server."""
import http.client
import json
import math
import socket
import subprocess
import tempfile
import time
from .intelligence import LocalTools, _vector

# Use a numeric loopback address for sockets and the server. Darwin sandbox
# policy syntax still uses "localhost"; socket addresses need not use DNS.
LOOPBACK_HOST = '127.0.0.1'


class GGUFEmbedder:
    """Use pinned bundle assets; never resolve a model name over the network.

    Context-manager lifetime owns the subprocess. Requests use a direct loopback
    connection, ignoring proxy environment variables. OS egress policy is supplied
    by the operator during strict offline qualification.
    """
    def __init__(self, manifest, startup_timeout=120, *, threads=None, task='embedding', device='cpu'):
        if threads is not None and (type(threads) is not int or not 1 <= threads <= 64):
            raise ValueError('invalid_model_thread_budget')
        if task not in ('embedding', 'reranking'):
            raise ValueError('invalid_model_task')
        if device not in ('cpu','metal') or (device != 'cpu' and task != 'reranking'):
            raise ValueError('unsupported_model_device')
        self.tools = LocalTools(manifest)
        executable = self.tools.asset('llama_server')
        model = self.tools.asset('bge' if task == 'embedding' else 'reranker')
        with socket.socket() as probe:
            probe.bind((LOOPBACK_HOST, 0))
            self.port = probe.getsockname()[1]
        self.log = tempfile.TemporaryFile()
        command = [str(executable), '-m', str(model),
            '--embedding' if task == 'embedding' else '--reranking', '--pooling', 'cls' if task == 'embedding' else 'rank', '--host', LOOPBACK_HOST,
            '--port', str(self.port), '--offline', '-c', '512', '-ngl', '0' if device=='cpu' else '99',
            '--device', 'none' if device=='cpu' else 'MTL0', '--no-repack']
        if threads is not None:
            command.extend(['-t', str(threads), '-tb', str(threads)])
        self.process = subprocess.Popen(command,
            stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log)
        deadline = time.monotonic() + startup_timeout
        try:
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    self.log.seek(0)
                    detail = self.log.read()[-6000:].decode('utf-8', errors='replace')
                    raise RuntimeError(
                        f'Embedding server exited before readiness (code {self.process.returncode}): {detail}')
                try:
                    self._request('GET', '/health')
                    break
                except (OSError, http.client.HTTPException, RuntimeError):
                    time.sleep(0.1)
            else:
                raise TimeoutError('Embedding server readiness timeout')
        except BaseException:
            self.close()
            raise

    def _request(self, method, path, value=None):
        connection = http.client.HTTPConnection(LOOPBACK_HOST, self.port, timeout=30)
        try:
            connection.request(method, path,
                body=None if value is None else json.dumps(value),
                headers={'Content-Type': 'application/json'})
            response = connection.getresponse()
            data = response.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                raise ValueError('model_response_limit')
            if response.status != 200:
                raise RuntimeError('Embedding HTTP status: ' + str(response.status))
            return json.loads(data)
        finally:
            connection.close()

    def encode(self, text, query=False):
        if not isinstance(text, str) or not text.strip():
            raise ValueError('Nonempty embedding text required')
        if query:
            text = 'Represent this sentence for searching relevant passages: ' + text
        data = self._request('POST', '/v1/embeddings', {'input': text})
        return _vector(data['data'][0]['embedding'])

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.log.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class GGUFReranker(GGUFEmbedder):
    """Score only explicitly selected candidate passages on loopback."""
    def __init__(self, manifest, startup_timeout=120, *, threads=None, device='cpu'):
        super().__init__(manifest, startup_timeout, threads=threads, task='reranking', device=device)

    def rerank(self, query, documents):
        if (not isinstance(query, str) or not query.strip() or len(query) > 4096
                or not isinstance(documents, list) or not 1 <= len(documents) <= 50
                or any(not isinstance(text, str) or not text.strip() or len(text) > 16384 for text in documents)):
            raise ValueError('invalid_reranking_input')
        scores = []
        # Keep each HTTP request bounded; a long list must not turn the 30-second
        # per-request deadline into a timeout for otherwise processable inputs.
        for offset in range(0,len(documents),4):
            batch=documents[offset:offset+4]
            response = self._request('POST', '/reranking', {'query':query, 'documents':batch, 'return_documents':False})
            rows = response.get('results') if isinstance(response, dict) else None
            if not isinstance(rows,list) or len(rows)!=len(batch):
                raise ValueError('invalid_reranker_response')
            chunk=[]
            for row in rows:
                if not isinstance(row,dict):raise ValueError('invalid_reranker_response')
                index,score=row.get('index'),row.get('relevance_score')
                if (type(index) is not int or not 0<=index<len(batch)
                        or type(score) not in (int,float) or not math.isfinite(score)):
                    raise ValueError('invalid_reranker_response')
                chunk.append({'index':offset+index,'score':score})
            if len({row['index'] for row in chunk})!=len(batch):raise ValueError('invalid_reranker_response')
            scores.extend(chunk)
        return sorted(scores, key=lambda row:(-row['score'],row['index']))
