"""The "Gift donations" link: only the videos for donations and new followers, and never the same one on two pages.

    python tests/test_obs_links.py -v"""
import asyncio
import json
import sys
import unittest
from pathlib import Path

import aiohttp

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bindings import Binding                                            # noqa: E402
from follows import new_video                                           # noqa: E402
from gifts import Gift                                                  # noqa: E402
from obs_server import PAGE, ObsServer                                  # noqa: E402

PORT = 8867


async def events(resp, want: str, secs: float = 0.6) -> list:
    """What this page hears about *want* in the next moment."""
    out, name = [], ""
    end = asyncio.get_running_loop().time() + secs
    while (left := end - asyncio.get_running_loop().time()) > 0:
        try:
            line = (await asyncio.wait_for(resp.content.readline(), left)).decode().strip()
        except asyncio.TimeoutError:
            break
        if line.startswith("event: "):
            name = line[7:]
        elif line.startswith("data: ") and name == want:
            out.append(json.loads(line[6:]))
    return out


class DonatePage(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.s = ObsServer(asyncio.get_running_loop(), ROOT / "logo", {})
        ok = asyncio.get_running_loop().create_future()
        self.s.start(PORT, lambda good, msg: ok.set_result((good, msg)))
        self.assertTrue((await ok)[0], ok.result())
        self.http = aiohttp.ClientSession()
        self.pages = []
        self.rain = await self.page()

    async def page(self, q: str = ""):
        r = await self.http.get(f"http://127.0.0.1:{PORT}/events{q}")
        self.pages.append(r)
        return r

    async def asyncTearDown(self):
        for r in self.pages:
            r.close()
        await self.http.close()
        await self.s._stop()

    def play(self, donate: bool):
        self.s.publish("media", {"url": "/media/x.webm", "kind": "video", "donate": donate})

    async def test_alone_the_rain_page_plays_it(self):
        self.play(True)
        self.assertEqual([m["apart"] for m in await events(self.rain, "media")], [False])

    async def test_an_open_donation_page_gets_it_alone(self):
        own = await self.page("?page=donate")
        self.play(True)
        self.play(False)
        for page in (self.rain, own):
            got = await events(page, "media")
            self.assertEqual([(m["donate"], m.get("apart")) for m in got], [(True, True), (False, None)])

    async def test_closed_again_the_rain_page_plays_it_at_once(self):
        own = await self.page("?page=donate")
        self.assertTrue(self.s.donate_page_open())
        own.close()
        await asyncio.sleep(0.3)                                        # long before the server's next ping (20 s)
        self.assertFalse(self.s.donate_page_open())
        self.play(True)
        self.assertEqual([m["apart"] for m in await events(self.rain, "media")], [False])

    def test_a_new_followers_video_belongs_to_it(self):
        self.assertIsInstance(new_video(), Gift)                          # app._show_media marks every Gift for that page
        self.assertNotIsInstance(Binding(word="x", key="", action="media"), Gift)

    def test_the_page_knows_the_link(self):
        for bit in ("Q.get('donate')==='only'", "?page=donate", "DONATE?!m.donate:m.apart"):
            self.assertIn(bit, PAGE)


if __name__ == "__main__":
    unittest.main()
