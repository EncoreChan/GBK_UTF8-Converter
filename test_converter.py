"""Unit tests for the GBK / UTF-8 mojibake converter."""

import unittest

from converter import convert_text, normal_to_mojibake


class TestMojibakeConverter(unittest.TestCase):
    """Tests for pure mojibake, pure normal, mixed text, and edge cases."""

    def test_pure_normal_to_mojibake(self) -> None:
        cases = [
            ("彻底黑了", "褰诲簳榛戜簡"),
            ("卧槽", "鍗фЫ"),
            ("我这里搞定了!", "鎴戣繖閲屾悶瀹氫簡!"),
            ("你好世界", "浣犲ソ涓栫晫"),
            ("灯又亮了", "鐏\ue21a張浜\ue1bb簡"),
            ("对不起对不起", "瀵逛笉璧峰\ue1ee涓嶈捣"),
            ("不知道", "涓嶇煡閬\ufffd"),
            ("一1二2三3", "涓\ufffd1浜\ufffd2涓\ufffd3"),
            ("测试，你好！", "娴嬭瘯锛屼綘濂斤紒"),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                res = convert_text(text)
                self.assertEqual(res.mode, "normal_to_mojibake")
                self.assertEqual(res.output, expected)

    def test_pure_mojibake_lossless_to_normal(self) -> None:
        cases = [
            ("褰诲簳榛戜簡", "彻底黑了"),
            ("鍗фЫ", "卧槽"),
            ("鎴戣繖閲屾悶瀹氫簡!", "我这里搞定了!"),
            ("瀵逛簡 灏忛洦鐨凲Q绌洪棿 杩欒竟鑳界湅瑙佷簡", "对了 小雨的QQ空间 这边能看见了"),
            ("鐏\ue21a張浜\ue1bb簡", "灯又亮了"),
            ("瀵逛笉璧峰\ue1ee涓嶈捣", "对不起对不起"),
        ]
        for mojibake, expected in cases:
            with self.subTest(mojibake=mojibake):
                res = convert_text(mojibake)
                self.assertEqual(res.mode, "mojibake_to_normal")
                self.assertEqual(res.output, expected)
                self.assertFalse(res.has_lossy_fffd)

    def test_pure_mojibake_strict_gbk_damaged_to_normal(self) -> None:
        cases = [
            ("鐏\ufffd鍙堜寒浜\ufffd", "\ufffd又亮\ufffd"),
            ("瀵逛笉璧峰\ufffd逛笉璧\ufffd", "对不起\ufffd不\ufffd"),
            ("濂逛笉鏄\ufffd14鍙峰氨涓嶈\ufffd佷簡鍚\ufffd", "她不\ufffd14号就不\ufffd了\ufffd"),
            ("涓嶇煡閬\ufffd", "不知\ufffd"),
            ("涓\ufffd", "\ufffd"),
        ]
        for mojibake, expected in cases:
            with self.subTest(mojibake=mojibake):
                res = convert_text(mojibake)
                self.assertEqual(res.mode, "mojibake_to_normal")
                self.assertEqual(res.output, expected)
                self.assertTrue(res.has_lossy_fffd)

    def test_mixed_text_multiline_and_qq_logs(self) -> None:
        qq_log = "乁~阿凯 14:36:23\n褰诲簳榛戜簡"
        res = convert_text(qq_log)
        self.assertEqual(res.mode, "mixed_to_normal")
        self.assertEqual(res.output, "乁~阿凯 14:36:23\n彻底黑了")

        multiline = "第一行正常文字\n浣犲ソ涓栫晫\n第三行也正常"
        res2 = convert_text(multiline)
        self.assertEqual(res2.mode, "mixed_to_normal")
        self.assertEqual(res2.output, "第一行正常文字\n你好世界\n第三行也正常")

    def test_mixed_text_inline_with_and_without_spaces(self) -> None:
        cases = [
            ("今天天气真好 褰诲簳榛戜簡 哈哈", "今天天气真好 彻底黑了 哈哈"),
            ("周围忽然变得褰诲簳榛戜簡！", "周围忽然变得彻底黑了！"),
            ("前面正常浣犲ソ涓栫晫后面正常", "前面正常你好世界后面正常"),
            ("阿凯说：鍗фЫ，真的假的？", "阿凯说：卧槽，真的假的？"),
            ("测试鎴戣繖閲屾悶瀹氫簡!结束", "测试我这里搞定了!结束"),
            ("浣犲ソ什么", "你好什么"),
            ("正常文字涓嶇煡閬\ufffd正常文字", "正常文字不知\ufffd正常文字"),
        ]
        for mixed, expected in cases:
            with self.subTest(mixed=mixed):
                res = convert_text(mixed)
                self.assertEqual(res.mode, "mixed_to_normal")
                self.assertEqual(res.output, expected)

    def test_false_positive_protection_on_normal_chinese(self) -> None:
        normals = [
            "什么",
            "突然停电了",
            "写一个转换器",
            "只转",
            "直直",
            "什么叫锟斤拷？",
            "参考视频千禧年网络怪谈中主人公写的乱码转换器",
        ]
        for text in normals:
            with self.subTest(text=text):
                res = convert_text(text)
                self.assertEqual(res.mode, "normal_to_mojibake")
                self.assertEqual(res.output, normal_to_mojibake(text))

    def test_lossless_roundtrip_even_length_chinese(self) -> None:
        phrases = [
            "彻底黑了",
            "灯又亮了",
            "对不起对不起",
            "我这里搞定了!",
            "我知道他们都在哪里，他们都在柳湾村晒谷场排队排队站的都直直的太好看了好看好看嘻嘻嘻嘻好看嘿嘿嘻嘻嘻嘻",
        ]
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                step1 = convert_text(phrase)
                self.assertEqual(step1.mode, "normal_to_mojibake")
                step2 = convert_text(step1.output)
                self.assertEqual(step2.mode, "mojibake_to_normal")
                self.assertEqual(step2.output, phrase)

    def test_empty_whitespace_and_ascii(self) -> None:
        res_empty = convert_text("")
        self.assertEqual(res_empty.mode, "empty")
        self.assertEqual(res_empty.output, "")

        for ascii_text in ["   \n\t", "Hello, World! 12345", "C:\\Windows\\System32"]:
            with self.subTest(ascii_text=ascii_text):
                res = convert_text(ascii_text)
                self.assertEqual(res.mode, "ascii_only")
                self.assertEqual(res.output, ascii_text)


if __name__ == "__main__":
    unittest.main()
