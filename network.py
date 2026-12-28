"""One review server owns one small cache of public responses."""
from collections import OrderedDict
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from http.client import IncompleteRead
import time


class SourceError(Exception):
    pass


def _limit_hint(headers):
    wait = headers.get('Retry-After', '')
    reset = headers.get('X-RateLimit-Reset', '')
    if wait.isdigit() and len(wait) < 7:
        return f'Retry in {wait} seconds.'
    if reset.isdigit() and len(reset) <= 10:
        return time.strftime('Retry after %H:%M UTC.', time.gmtime(int(reset)+60))
    return 'Check GitHub access or wait before retrying.'


def _retry_delay(error):
    code = error.code
    if code in (403, 429):
        raise SourceError(f'GitHub access limited ({code}). '+_limit_hint(error.headers)) from None
    retry = error.headers.get('Retry-After') or '0'
    if code not in (408, 500, 502, 503, 504):
        raise SourceError(f'GitHub returned {code}. Check the public source.') from None
    if retry not in ('0', '1', '2'):
        raise SourceError('GitHub requested a delay. Retry later.') from None
    return int(retry)


class PublicReader:
    def __init__(self, limit, open_url=urlopen, wait=time.sleep):
        self.limit, self.open, self.wait = limit, open_url, wait
        self.responses = OrderedDict()
        self.lock = Lock()

    def _read(self, url, headers):
        with self.open(Request(url, headers=headers), timeout=15) as response:
            raw = response.read(self.limit+1)
            if response.geturl() != url or len(raw) > self.limit:
                raise SourceError('Unexpected GitHub response. Check the source.')
            text = raw.decode('utf-8')
            key, tag = 'If-None-Match', response.headers.get('ETag')
            if not tag:
                key, tag = 'If-Modified-Since', response.headers.get('Last-Modified')
            with self.lock:
                self.responses.pop(url, None)
                if tag:
                    self.responses[url] = (key, tag, text)
                if len(self.responses) > 12:
                    self.responses.popitem(last=False)
            return text

    def __call__(self, url):
        with self.lock:
            prior = self.responses.get(url)
        headers = {'User-Agent':'ProfileReview/2', 'Cache-Control':'no-cache'}
        if prior:
            headers[prior[0]] = prior[1]
        for delay in (.35, .7, None):
            minimum = 0
            try:
                return self._read(url, headers)
            except HTTPError as error:
                error.close()
                if prior and (error.code, error.geturl()) == (304, url):
                    return prior[2]
                minimum = _retry_delay(error)
            except (TimeoutError, ConnectionError, URLError, IncompleteRead):
                pass
            if delay is not None:
                self.wait(max(delay, minimum))
        raise SourceError('GitHub did not respond after three attempts. Retry when connected.')


class ReviewScans:
    """Reuse a successful public inventory for comparison only, for five minutes."""
    def __init__(self, clock=time.monotonic):
        self.clock, self.recent, self.lock = clock, None, Lock()

    def get(self, action, reader):
        with self.lock:
            now = self.clock()
            if action=='compare' and self.recent and now-self.recent[0]<300:
                return self.recent[1]
            self.recent = None
            result = reader()
            self.recent = (self.clock(),result)
            return result
