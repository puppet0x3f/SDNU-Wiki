import tempfile
import unittest
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from scripts.feed import SOURCES, collect, publish, read, save, scan


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work, self.public = Path(tmp.name)/'work', Path(tmp.name)/'public'
        self.path = self.public / 'notices.json'
        self.row = dict(id='example', school='测试大学', college='测试学院',
                        url='https://www.cs.sdu.edu.cn/info/1068/1.htm',
                        title='夏令营', type='夏令营', posted='2026-05-01',
                        checked='2026-05-02', summary='测试', end='2026-06-10')
        save(self.path, [self.row])

    def test_scan_and_review(self):
        text = '6 月 10 日'
        source = SOURCES[0]

        def fetch(url):
            link = '<a href="info/1068/1.htm">夏令营</a>'
            html = link * 2 if url == source['url'] else f'<div class="v_news_content">{text}</div>'
            return BeautifulSoup(html, 'html.parser')

        queue, state = {}, {}
        collect(source, queue, state, fetch)
        self.assertEqual(len(queue), 1)
        queue.clear()
        collect(source, queue, state, fetch)
        self.assertFalse(queue)
        text = '延期至 6 月 15 日'
        collect(source, queue, state, fetch)
        self.assertIn('+' + text, queue[self.row['url']]['diff'])
        self.assertEqual(read(self.path, []), [self.row])
        save(self.work / 'pending.json', queue)
        save(self.work / 'reviewed.json', [dict(self.row, end='2026-06-15', text='private')])
        publish(self.work, self.public)
        new = read(self.path, [])
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]['end'], '2026-06-15')
        self.assertNotIn('text', new[0])
        self.assertFalse(read(self.work / 'pending.json', {}))
        self.assertEqual(read(self.work / 'previous.json', []), [self.row])

    def test_timeout(self):
        def fail(url):
            raise requests.Timeout("模拟超时")
        save(self.public/'sources.json', {SOURCES[0]['url']: {'last':'2026-05-02'}})
        self.assertTrue(scan(self.work, self.public, fail))
        self.assertEqual(read(self.path, []), [self.row])
        self.assertEqual(read(self.public/'sources.json', {})[SOURCES[0]['url']],
                         {'last':'2026-05-02','failed':True})

    def test_invalid_date_preserves_public_copy(self):
        save(self.work / 'reviewed.json', [dict(self.row, end='2026-02-30')])
        with self.assertRaises(ValueError):
            publish(self.work, self.public)
        self.assertEqual(read(self.path, []), [self.row])
