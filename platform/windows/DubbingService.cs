using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.WebSockets;
using System.Security;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

namespace FoneBrowser
{
    internal sealed class SubtitleCue
    {
        public int id { get; set; }
        public double start { get; set; }
        public double end { get; set; }
        public string text { get; set; } = "";
        public bool translated { get; set; }
    }

    internal static class DubbingService
    {
        public const string DefaultVoice = "vi-VN-HoaiMyNeural";

        public static readonly Tuple<string, string>[] Voices = new[]
        {
            Tuple.Create("vi-VN-HoaiMyNeural", "Hoài My (Nữ · Truyền cảm)"),
            Tuple.Create("vi-VN-NamMinhNeural", "Nam Minh (Nam · Trầm ấm)"),
        };

        private const string EdgeHost = "speech.platform.bing.com";
        private const string EdgePath = "/consumer/speech/synthesize/readaloud/edge/v1";
        private const string TrustedClientToken = "6A5AA1D4EAFF4E9FB37E23D68491D6F4";
        private const string SecMsGecVersion = "2-143.0.3650.75";
        private const long WinEpoch = 11644473600L;

        private static readonly HttpClient Http = CreateHttpClient();
        private static readonly ConcurrentDictionary<string, byte[]> TtsCache = new ConcurrentDictionary<string, byte[]>();
        private static readonly ConcurrentDictionary<string, string> TranslateCache = new ConcurrentDictionary<string, string>();
        private static double _clockSkewSeconds;
        private static int _edgeConsecutiveFails;
        private static DateTime _edgeCooldownUntilUtc = DateTime.MinValue;

        private static readonly uint[] Sha256Init = {
            0x6A09E667u, 0xBB67AE85u, 0x3C6EF372u, 0xA54FF53Au,
            0x510E527Fu, 0x9B05688Cu, 0x1F83D9ABu, 0x5BE0CD19u
        };
        private static readonly uint[] Sha256State = {
            0xFD9FBEA2u, 0x91243CE7u, 0xBE499094u, 0xCD2E1E0Au,
            0x6C006F49u, 0x04BD35ABu, 0xFEB0A7E4u, 0x03EFFBD2u
        };
        private static readonly uint[] Sha256Schedule = {
            0xEB24BF9Eu, 0x1558691Fu, 0xA0C09EE2u, 0x0CFA32BAu,
            0xA622EE8Cu, 0xD1DD9491u, 0xC0DD25A0u, 0xF9E70AB6u,
            0xF0C31573u, 0x7058CE4Eu, 0x7188E606u, 0x00E5AB33u,
            0xD258B060u, 0x72766564u
        };
        private static readonly uint[] Sha256K = {
            0x428A2F98u, 0x71374491u, 0xB5C0FBCFu, 0xE9B5DBA5u, 0x3956C25Bu, 0x59F111F1u, 0x923F82A4u, 0xAB1C5ED5u,
            0xD807AA98u, 0x12835B01u, 0x243185BEu, 0x550C7DC3u, 0x72BE5D74u, 0x80DEB1FEu, 0x9BDC06A7u, 0xC19BF174u,
            0xE49B69C1u, 0xEFBE4786u, 0x0FC19DC6u, 0x240CA1CCu, 0x2DE92C6Fu, 0x4A7484AAu, 0x5CB0A9DCu, 0x76F988DAu,
            0x983E5152u, 0xA831C66Du, 0xB00327C8u, 0xBF597FC7u, 0xC6E00BF3u, 0xD5A79147u, 0x06CA6351u, 0x14292967u,
            0x27B70A85u, 0x2E1B2138u, 0x4D2C6DFCu, 0x53380D13u, 0x650A7354u, 0x766A0ABBu, 0x81C2C92Eu, 0x92722C85u,
            0xA2BFE8A1u, 0xA81A664Bu, 0xC24B8B70u, 0xC76C51A3u, 0xD192E819u, 0xD6990624u, 0xF40E3585u, 0x106AA070u,
            0x19A4C116u, 0x1E376C08u, 0x2748774Cu, 0x34B0BCB5u, 0x391C0CB3u, 0x4ED8AA4Au, 0x5B9CCA4Fu, 0x682E6FF3u,
            0x748F82EEu, 0x78A5636Fu, 0x84C87814u, 0x8CC70208u, 0x90BEFFFAu, 0xA4506CEBu, 0xBEF9A3F7u, 0xC67178F2u
        };
        private const uint Sha256Adj = 0xC9DC06A7u;
        private static readonly uint[,] Cs64Coeff = {
            { 0xE82E91B1u, 0xB32700D0u }, { 0x44DE24C6u, 0x88DFF51Du },
            { 0x3BEB65BCu, 0x29514038u }, { 0xC89C5933u, 0xB328CBDFu },
            { 0x8D1EC211u, 0xD405B4D5u }, { 0x314EF5D5u, 0x26E55F3Cu },
            { 0xE92491B1u, 0x607801C6u }, { 0xF0A5B9D5u, 0x82B2C1FBu },
            { 0x06064CF3u, 0xFA51A3DAu }, { 0xDA79FA60u, 0x207CC464u },
            { 0xBED20560u, 0x3C3C74F3u }, { 0x89F9C9F8u, 0xD2D14B61u },
            { 0x35FA38C6u, 0xBB04A2C1u }, { 0xCB49E3C6u, 0xC5626167u }
        };

        private static readonly Regex NoiseRe = new Regex(
            @"(\[(?:music|applause|laughter|cheering|âm nhạc|nhạc|vỗ tay|cười|tiếng [^\]]{1,25})\]|\((?:music|applause|laughter|âm nhạc|nhạc|vỗ tay)\)|[♪♫♬]+)",
            RegexOptions.IgnoreCase | RegexOptions.Compiled);
        private static readonly Regex HtmlTagRe = new Regex("<[^>]+>", RegexOptions.Compiled);
        private static readonly Regex VttTimeRe = new Regex(
            @"(?<start>(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*(?<end>(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})",
            RegexOptions.Compiled);

        private const string ViMarkers = "ăđơưĂĐƠƯạảấầẩẫậắằẳẵặẹẻẽếềểễệịỉĩọỏốồổỗộớờởỡợụủũứừửữựỵỷỹ";
        private const string ViChars = "ăâđêôơưĂÂĐÊÔƠƯàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵÀẢÃÁẠẰẲẴẮẶẦẨẪẤẬÈẺẼÉẸỀỂỄẾỆÌỈĨÍỊÒỎÕÓỌỒỔỖỐỘỜỞỠỚỢÙỦŨÚỤỪỬỮỨỰỲỶỸÝỴ";

        private static HttpClient CreateHttpClient()
        {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            var cli = new HttpClient { Timeout = TimeSpan.FromSeconds(12) };
            cli.DefaultRequestHeaders.TryAddWithoutValidation(
                "User-Agent",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0");
            return cli;
        }

        private static uint Rol16(uint v) => (v << 16) | (v >> 16);
        private static uint RotR(uint v, int n) => (v >> n) | (v << (32 - n));
        private static uint Sigma0(uint v) => RotR(v, 7) ^ RotR(v, 18) ^ (v >> 3);
        private static uint Sigma1(uint v) => RotR(v, 17) ^ RotR(v, 19) ^ (v >> 10);

        private static uint[] Sha256Rounds(uint[] st, uint[] w, int firstRound = 0)
        {
            uint a = st[0], b = st[1], c = st[2], d = st[3], e = st[4], f = st[5], g = st[6], h = st[7];
            for (int i = firstRound; i < 64; i++)
            {
                uint k = (firstRound == 14 && i == 14) ? Sha256Adj : Sha256K[i];
                uint s1 = RotR(e, 6) ^ RotR(e, 11) ^ RotR(e, 25);
                uint ch = g ^ (e & (f ^ g));
                uint t1 = h + s1 + ch + k + w[i];
                uint s0 = RotR(a, 2) ^ RotR(a, 13) ^ RotR(a, 22);
                uint maj = (a & b) | (c & (a | b));
                uint t2 = s0 + maj;
                h = g; g = f; f = e; e = d + t1;
                d = c; c = b; b = a; a = t1 + t2;
            }
            return new[] { a, b, c, d, e, f, g, h };
        }

        private static void ExpandSchedule(uint[] w, int start = 16)
        {
            for (int i = start; i < 64; i++)
                w[i] = Sigma1(w[i - 2]) + w[i - 7] + Sigma0(w[i - 15]) + w[i - 16];
        }

        private static byte[] EdgeSha256Digest(byte[] data)
        {
            uint[] w = new uint[64];
            w[14] = ((uint)data[0] << 16) | ((uint)data[1] << 8) | data[2];
            w[15] = ((uint)data[3] << 24) | ((uint)data[4] << 16) | ((uint)data[5] << 8) | data[6];
            for (int i = 16; i < 30; i++)
            {
                uint v = Sha256Schedule[i - 16];
                if (i - 2 >= 14) v += (i == 16) ? (Sigma1(w[i - 2]) ^ 0x000B92C0u) : Sigma1(w[i - 2]);
                if (i - 7 >= 14) v += w[i - 7];
                if (i - 15 >= 14) v += (i == 29) ? (Sigma0(w[i - 15]) ^ 0x059C0B80u) : Sigma0(w[i - 15]);
                w[i] = v;
            }
            w[30] = Sigma1(w[28]) + w[23] + Sigma0(w[15]) + w[14] + Sha256Adj - Sha256K[14];
            ExpandSchedule(w, 31);
            uint[] wk = Sha256Rounds(Sha256State, w, 14);
            uint[] state = new uint[8];
            for (int i = 0; i < 8; i++) state[i] = Sha256Init[i] + wk[i];

            ulong totalLen = (ulong)(57 + data.Length);
            int rem = data.Length - 7;
            int padZeros = (int)((55 - (long)totalLen % 64 + 64) % 64);
            byte[] padded = new byte[rem + 1 + padZeros + 8];
            Buffer.BlockCopy(data, 7, padded, 0, rem);
            padded[rem] = 0x80;
            ulong bitLen = totalLen * 8UL;
            for (int i = 0; i < 8; i++)
                padded[padded.Length - 1 - i] = (byte)((bitLen >> (i * 8)) & 0xFF);

            for (int off = 0; off < padded.Length; off += 64)
            {
                uint[] bw = new uint[64];
                for (int i = 0; i < 16; i++)
                {
                    int p = off + i * 4;
                    bw[i] = ((uint)padded[p] << 24) | ((uint)padded[p + 1] << 16) | ((uint)padded[p + 2] << 8) | padded[p + 3];
                }
                ExpandSchedule(bw, 16);
                uint[] bwk = Sha256Rounds(state, bw, 0);
                for (int i = 0; i < 8; i++) state[i] += bwk[i];
            }

            byte[] outBytes = new byte[32];
            for (int i = 0; i < 8; i++)
            {
                outBytes[i * 4] = (byte)(state[i] >> 24);
                outBytes[i * 4 + 1] = (byte)(state[i] >> 16);
                outBytes[i * 4 + 2] = (byte)(state[i] >> 8);
                outBytes[i * 4 + 3] = (byte)(state[i] & 0xFF);
            }
            return outBytes;
        }

        private static byte[] EdgeCs64Digest(byte[] data, byte[] digest)
        {
            uint ka = BitConverter.ToUInt32(digest, 0) | 1u;
            uint kb = BitConverter.ToUInt32(digest, 4) | 1u;
            uint fac0 = ka * 0x82893933u;
            uint fac1 = kb * 0x82893933u;

            var terms = new List<uint>(48);
            var offs = new List<uint>(48);
            for (int i = 0; i < 14; i++)
            {
                terms.Add(Cs64Coeff[i, 0] * ((i % 2 == 0) ? fac0 : fac1));
                offs.Add(Cs64Coeff[i, 1]);
            }

            byte[] raw = new byte[1 + data.Length];
            Buffer.BlockCopy(data, 0, raw, 1, data.Length);
            int padLen = ((raw.Length + 3) / 4) * 4;
            if ((padLen / 4) % 2 != 0) padLen += 4;
            byte[] pad = new byte[padLen];
            Buffer.BlockCopy(raw, 0, pad, 0, raw.Length);

            int wordCount = padLen / 4;
            for (int i = 0; i < wordCount; i++)
            {
                uint wd = BitConverter.ToUInt32(pad, i * 4);
                uint t = wd * ((i % 2 == 0) ? ka : kb);
                uint o = Rol16(wd) * ((i % 2 == 0) ? 0xEF0569FBu : 0xC31713DBu);
                if (i == 0)
                {
                    t += 0xF2F90B1Au * fac0;
                    o += 0x0B1A0000u;
                }
                terms.Add(t);
                offs.Add(o);
            }

            uint sa = 0, sl = 0, st = 0, acc = 0;
            for (int i = 0; i < terms.Count; i += 2)
            {
                uint x = terms[i], y = terms[i + 1];
                uint t = Rol16(offs[i] + x);
                uint q = t * 0x76F50F34u;
                sa += Rol16(q) * 0xC3EFEA97u + q;

                t = Rol16(offs[i + 1] + y);
                q = t * 0x1881CE3Cu;
                sl = Rol16(q) * 0x35BD1EC9u + q;
                sa += sl;

                st = st * ka + x;
                st = Rol16(st) * 0xCF98B111u;
                st = Rol16(st) * 0x87085B9Fu;
                st = Rol16(st) * 0x12CEB96Du;
                st = Rol16(st) * 0x257E1D83u;
                acc += st;

                t = st * kb + y;
                t = Rol16(t) * 0xA27416F5u;
                t = Rol16(t) * 0xD38396FFu;
                t = Rol16(t) * 0x7C932B89u;
                st = Rol16(t) * 0xBFA49F69u;
                acc += st;
            }

            byte[] res = new byte[8];
            Buffer.BlockCopy(BitConverter.GetBytes(sl ^ st), 0, res, 0, 4);
            Buffer.BlockCopy(BitConverter.GetBytes(sa ^ acc), 0, res, 4, 4);
            return res;
        }

        private static string GenerateSecMsGecV2()
        {
            double unix = (DateTime.UtcNow - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalSeconds + _clockSkewSeconds;
            double ticks = unix + WinEpoch;
            ticks -= ticks % 300.0;
            ticks *= 1e7;
            byte[] raw = Encoding.ASCII.GetBytes(ticks.ToString("F0", CultureInfo.InvariantCulture) + TrustedClientToken);
            byte[] dig = EdgeSha256Digest(raw);
            byte[] cs = EdgeCs64Digest(raw, dig);
            return BitConverter.ToString(cs).Replace("-", "") + "-" + BitConverter.ToString(dig).Replace("-", "");
        }

        private static string RandomHex(int bytesLen)
        {
            byte[] buf = new byte[bytesLen];
            using (var rng = RandomNumberGenerator.Create()) rng.GetBytes(buf);
            return BitConverter.ToString(buf).Replace("-", "");
        }

        public static string CleanCaptionText(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return "";
            string s = WebUtility.HtmlDecode(text);
            s = HtmlTagRe.Replace(s, " ");
            s = s.Replace("\u200b", "").Replace("\ufeff", "");
            s = NoiseRe.Replace(s, " ");
            s = Regex.Replace(s, @"\s+", " ").Trim();
            return s;
        }

        public static bool IsVietnameseText(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return false;
            int letters = 0, vi = 0;
            foreach (char ch in text)
            {
                if (!char.IsLetter(ch)) continue;
                letters++;
                if (ViMarkers.IndexOf(ch) >= 0) return true;
                if (ViChars.IndexOf(ch) >= 0) vi++;
            }
            return letters > 0 && ((double)vi / letters) >= 0.08;
        }

        public static async Task<string> TranslateToVietnameseAsync(string text, string srcLang = "auto")
        {
            string clean = CleanCaptionText(text);
            if (string.IsNullOrEmpty(clean)) return "";
            if (IsVietnameseText(clean)) return clean;

            string key = (srcLang ?? "auto") + ":" + clean;
            if (TranslateCache.TryGetValue(key, out string hit)) return hit;

            try
            {
                string url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=" +
                    Uri.EscapeDataString(string.IsNullOrEmpty(srcLang) ? "auto" : srcLang) +
                    "&tl=vi&dt=t&q=" + Uri.EscapeDataString(clean);
                string json = await Http.GetStringAsync(url);
                var ser = new JavaScriptSerializer();
                var arr = ser.DeserializeObject(json) as object[];
                var sb = new StringBuilder();
                if (arr != null && arr.Length > 0 && arr[0] is object[] segs)
                {
                    foreach (var s in segs)
                    {
                        if (s is object[] pair && pair.Length > 0 && pair[0] != null)
                            sb.Append(pair[0].ToString());
                    }
                }
                string res = CleanCaptionText(sb.ToString());
                if (string.IsNullOrEmpty(res)) res = clean;
                if (TranslateCache.Count > 512) TranslateCache.Clear();
                TranslateCache[key] = res;
                return res;
            }
            catch
            {
                return clean;
            }
        }

        public static async Task<byte[]> SynthesizeVietnameseTtsAsync(string text, string voice, double rate, string customUrl)
        {
            string clean = CleanCaptionText(text);
            if (string.IsNullOrEmpty(clean)) return Array.Empty<byte>();
            string vid = Voices.Any(v => v.Item1 == voice) ? voice : DefaultVoice;
            double r = Math.Max(0.75, Math.Min(1.5, rate));
            string ckey = $"{customUrl}|{vid}|{r:F2}|{clean}";
            if (TtsCache.TryGetValue(ckey, out byte[] cached)) return cached;

            byte[] audio = null;

            if (!string.IsNullOrWhiteSpace(customUrl) && customUrl.StartsWith("http", StringComparison.OrdinalIgnoreCase))
            {
                try
                {
                    var ser = new JavaScriptSerializer();
                    string body = ser.Serialize(new { model = "tts-1", input = clean, voice = vid, speed = r, response_format = "mp3" });
                    using (var resp = await Http.PostAsync(customUrl.Trim(), new StringContent(body, Encoding.UTF8, "application/json")))
                    {
                        if (resp.IsSuccessStatusCode)
                            audio = await resp.Content.ReadAsByteArrayAsync();
                    }
                }
                catch { audio = null; }
            }

            if ((audio == null || audio.Length < 128) && DateTime.UtcNow >= _edgeCooldownUntilUtc)
            {
                try
                {
                    audio = await SynthesizeEdgeNeuralAsync(clean, vid, r);
                    if (audio != null && audio.Length >= 128)
                    {
                        _edgeConsecutiveFails = 0;
                        _edgeCooldownUntilUtc = DateTime.MinValue;
                    }
                }
                catch { audio = null; }
                if (audio == null || audio.Length < 128)
                {
                    _edgeConsecutiveFails++;
                    if (_edgeConsecutiveFails >= 2)
                        _edgeCooldownUntilUtc = DateTime.UtcNow.AddSeconds(75);
                }
            }

            if (audio == null || audio.Length < 128)
            {
                try
                {
                    audio = await SynthesizeGoogleFallbackAsync(clean);
                }
                catch { audio = Array.Empty<byte>(); }
            }

            if (audio != null && audio.Length > 128)
            {
                if (TtsCache.Count > 128) TtsCache.Clear();
                TtsCache[ckey] = audio;
            }
            return audio ?? Array.Empty<byte>();
        }

        private static async Task<byte[]> SynthesizeEdgeNeuralAsync(string text, string voice, double rate)
        {
            string gec = GenerateSecMsGecV2();
            string cid = Guid.NewGuid().ToString("N");
            string muid = RandomHex(16);
            string wsUrl = $"wss://{EdgeHost}{EdgePath}?TrustedClientToken={TrustedClientToken}&ConnectionId={cid}&Sec-MS-GEC={gec}&Sec-MS-GEC-Version={SecMsGecVersion}";

            using (var ws = new ClientWebSocket())
            {
                ws.Options.SetRequestHeader("Origin", "chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold");
                ws.Options.SetRequestHeader("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0");
                ws.Options.SetRequestHeader("Cookie", $"muid={muid};");
                ws.Options.SetRequestHeader("Pragma", "no-cache");
                ws.Options.SetRequestHeader("Cache-Control", "no-cache");

                using (var cts = new CancellationTokenSource(TimeSpan.FromSeconds(12)))
                {
                    await ws.ConnectAsync(new Uri(wsUrl), cts.Token);
                    string ts = DateTime.UtcNow.ToString("ddd MMM dd yyyy HH:mm:ss 'GMT+0000 (Coordinated Universal Time)'", CultureInfo.InvariantCulture);

                    string cfg = $"X-Timestamp:{ts}\r\nContent-Type:application/json; charset=utf-8\r\nPath:speech.config\r\n\r\n" +
                        "{\"context\":{\"synthesis\":{\"audio\":{\"metadataoptions\":{\"sentenceBoundaryEnabled\":\"true\",\"wordBoundaryEnabled\":\"false\"},\"outputFormat\":\"audio-24khz-48kbitrate-mono-mp3\"}}}}\r\n";
                    byte[] cfgBytes = Encoding.UTF8.GetBytes(cfg);
                    await ws.SendAsync(new ArraySegment<byte>(cfgBytes), WebSocketMessageType.Text, true, cts.Token);

                    int pct = (int)Math.Round((rate - 1.0) * 100.0);
                    string rateStr = pct >= 0 ? "+" + pct + "%" : pct + "%";
                    string safeText = SecurityElement.Escape(text) ?? text;
                    string ssml = $"X-RequestId:{Guid.NewGuid():N}\r\nContent-Type:application/ssml+xml\r\nX-Timestamp:{ts}Z\r\nPath:ssml\r\n\r\n" +
                        $"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='vi-VN'>" +
                        $"<voice name='{voice}'><prosody pitch='+0Hz' rate='{rateStr}' volume='+0%'>{safeText}</prosody></voice></speak>";
                    byte[] ssmlBytes = Encoding.UTF8.GetBytes(ssml);
                    await ws.SendAsync(new ArraySegment<byte>(ssmlBytes), WebSocketMessageType.Text, true, cts.Token);

                    using (var audioMs = new MemoryStream())
                    {
                        byte[] buf = new byte[16384];
                        using (var frameMs = new MemoryStream())
                        {
                            while (ws.State == WebSocketState.Open)
                            {
                                frameMs.SetLength(0);
                                WebSocketReceiveResult res;
                                do
                                {
                                    res = await ws.ReceiveAsync(new ArraySegment<byte>(buf), cts.Token);
                                    if (res.MessageType == WebSocketMessageType.Close) return audioMs.ToArray();
                                    frameMs.Write(buf, 0, res.Count);
                                } while (!res.EndOfMessage);

                                byte[] frame = frameMs.ToArray();
                                if (res.MessageType == WebSocketMessageType.Text)
                                {
                                    string txt = Encoding.UTF8.GetString(frame);
                                    if (txt.Contains("Path:turn.end")) break;
                                }
                                else if (res.MessageType == WebSocketMessageType.Binary && frame.Length > 2)
                                {
                                    int hlen = (frame[0] << 8) | frame[1];
                                    if (2 + hlen < frame.Length)
                                    {
                                        string hdr = Encoding.ASCII.GetString(frame, 2, hlen);
                                        if (hdr.Contains("Path:audio"))
                                            audioMs.Write(frame, 2 + hlen, frame.Length - 2 - hlen);
                                    }
                                }
                            }
                        }
                        return audioMs.ToArray();
                    }
                }
            }
        }

        private static async Task<byte[]> SynthesizeGoogleFallbackAsync(string text)
        {
            string trimmed = text.Length > 180 ? text.Substring(0, 180) : text;
            string url = "https://translate.googleapis.com/translate_tts?ie=UTF-8&client=tw-ob&tl=vi&q=" + Uri.EscapeDataString(trimmed);
            return await Http.GetByteArrayAsync(url);
        }

        public static async Task<string> FetchUrlTextAsync(string url, string referer)
        {
            using (var req = new HttpRequestMessage(HttpMethod.Get, url))
            {
                if (!string.IsNullOrWhiteSpace(referer))
                    req.Headers.TryAddWithoutValidation("Referer", referer);
                using (var resp = await Http.SendAsync(req))
                {
                    resp.EnsureSuccessStatusCode();
                    return await resp.Content.ReadAsStringAsync();
                }
            }
        }

        private static double ParseTs(string ts)
        {
            string s = ts.Trim().Replace(',', '.');
            var p = s.Split(':');
            if (p.Length == 3) return int.Parse(p[0]) * 3600 + int.Parse(p[1]) * 60 + double.Parse(p[2], CultureInfo.InvariantCulture);
            if (p.Length == 2) return int.Parse(p[0]) * 60 + double.Parse(p[1], CultureInfo.InvariantCulture);
            return double.Parse(p[0], CultureInfo.InvariantCulture);
        }

        public static List<SubtitleCue> ParseYoutubeJson3(string rawJson)
        {
            var list = new List<SubtitleCue>();
            if (string.IsNullOrWhiteSpace(rawJson)) return list;
            try
            {
                var ser = new JavaScriptSerializer { MaxJsonLength = 32 * 1024 * 1024 };
                var root = ser.DeserializeObject(rawJson) as Dictionary<string, object>;
                if (root == null || !root.ContainsKey("events") || !(root["events"] is object[] events)) return list;
                foreach (var item in events)
                {
                    if (!(item is Dictionary<string, object> ev)) continue;
                    if (!ev.ContainsKey("segs") || !(ev["segs"] is object[] segs)) continue;
                    var sb = new StringBuilder();
                    foreach (var s in segs)
                    {
                        if (s is Dictionary<string, object> sd && sd.ContainsKey("utf8") && sd["utf8"] != null)
                            sb.Append(sd["utf8"].ToString());
                    }
                    string txt = CleanCaptionText(sb.ToString());
                    if (string.IsNullOrEmpty(txt)) continue;
                    double start = ev.ContainsKey("tStartMs") ? Convert.ToDouble(ev["tStartMs"]) / 1000.0 : 0.0;
                    double dur = ev.ContainsKey("dDurationMs") ? Convert.ToDouble(ev["dDurationMs"]) / 1000.0 : 2.5;
                    if (dur <= 0.15) dur = 2.0;
                    list.Add(new SubtitleCue { start = Math.Max(0, start), end = Math.Max(start + 0.2, start + dur), text = txt });
                }
            }
            catch { }
            return list;
        }

        public static List<SubtitleCue> ParseWebVtt(string vtt)
        {
            var list = new List<SubtitleCue>();
            if (string.IsNullOrWhiteSpace(vtt)) return list;
            var lines = vtt.Replace("\r\n", "\n").Replace("\r", "\n").Split('\n');
            int i = 0;
            while (i < lines.Length)
            {
                var m = VttTimeRe.Match(lines[i]);
                if (!m.Success) { i++; continue; }
                double start = ParseTs(m.Groups["start"].Value);
                double end = ParseTs(m.Groups["end"].Value);
                i++;
                var body = new List<string>();
                while (i < lines.Length && !string.IsNullOrWhiteSpace(lines[i]))
                {
                    body.Add(lines[i].Trim());
                    i++;
                }
                string txt = CleanCaptionText(string.Join(" ", body));
                if (!string.IsNullOrEmpty(txt))
                    list.Add(new SubtitleCue { start = Math.Max(0, start), end = Math.Max(start + 0.25, end), text = txt });
            }
            return list;
        }

        public static List<SubtitleCue> MergeSubtitleCues(IEnumerable<SubtitleCue> cues)
        {
            var ordered = cues.Where(c => !string.IsNullOrEmpty(CleanCaptionText(c.text))).OrderBy(c => c.start).ToList();
            if (ordered.Count == 0) return ordered;
            var merged = new List<SubtitleCue>();
            double cs = ordered[0].start, ce = ordered[0].end;
            string ct = CleanCaptionText(ordered[0].text);

            for (int i = 1; i < ordered.Count; i++)
            {
                var nxt = ordered[i];
                string nt = CleanCaptionText(nxt.text);
                if (string.IsNullOrEmpty(nt)) continue;
                if (nt == ct || ct.EndsWith(nt, StringComparison.Ordinal)) { ce = Math.Max(ce, nxt.end); continue; }
                if (nt.StartsWith(ct, StringComparison.Ordinal) && nt.Length > ct.Length) { ct = nt; ce = Math.Max(ce, nxt.end); continue; }

                double gap = nxt.start - ce;
                bool endsSent = Regex.IsMatch(ct, @"[.!?…。！？]$");
                bool shortRapid = endsSent && gap <= 0.45 && ct.Length <= 42 && (ct.Length + 1 + nt.Length) <= 120 && (Math.Max(ce, nxt.end) - cs) <= 5.5;
                if ((!endsSent && gap <= 1.15 && (ct.Length + 1 + nt.Length) <= 165 && (Math.Max(ce, nxt.end) - cs) <= 7.5) || shortRapid)
                {
                    ct = ct + " " + nt;
                    ce = Math.Max(ce, nxt.end);
                }
                else
                {
                    merged.Add(new SubtitleCue { start = cs, end = ce, text = ct });
                    cs = nxt.start; ce = nxt.end; ct = nt;
                }
            }
            merged.Add(new SubtitleCue { start = cs, end = ce, text = ct });
            for (int i = 0; i < merged.Count - 1; i++)
            {
                if (merged[i].end > merged[i + 1].start + 0.15)
                    merged[i].end = Math.Max(merged[i].start + 0.4, merged[i + 1].start);
            }
            return merged;
        }

        public static List<SubtitleCue> ParseTimedTextXml(string xml)
        {
            var list = new List<SubtitleCue>();
            if (string.IsNullOrWhiteSpace(xml)) return list;
            foreach (Match m in Regex.Matches(xml, @"<p\b([^>]*)>(.*?)</p>", RegexOptions.Singleline | RegexOptions.IgnoreCase))
            {
                string attrs = m.Groups[1].Value;
                var tm = Regex.Match(attrs, @"\bt=""(\d+)""");
                if (!tm.Success) continue;
                var dm = Regex.Match(attrs, @"\bd=""(\d+)""");
                string txt = CleanCaptionText(m.Groups[2].Value);
                if (string.IsNullOrEmpty(txt)) continue;
                double start = double.Parse(tm.Groups[1].Value, CultureInfo.InvariantCulture) / 1000.0;
                double dur = dm.Success ? double.Parse(dm.Groups[1].Value, CultureInfo.InvariantCulture) / 1000.0 : 2.2;
                list.Add(new SubtitleCue { start = Math.Max(0, start), end = Math.Max(start + 0.25, start + Math.Max(0.3, dur)), text = txt });
            }
            if (list.Count > 0) return list;
            foreach (Match m in Regex.Matches(xml, @"<text\b([^>]*)>(.*?)</text>", RegexOptions.Singleline | RegexOptions.IgnoreCase))
            {
                string attrs = m.Groups[1].Value;
                var sm = Regex.Match(attrs, @"\bstart=""([\d.]+)""");
                if (!sm.Success) continue;
                var dm = Regex.Match(attrs, @"\bdur=""([\d.]+)""");
                string txt = CleanCaptionText(m.Groups[2].Value);
                if (string.IsNullOrEmpty(txt)) continue;
                double start = double.Parse(sm.Groups[1].Value, CultureInfo.InvariantCulture);
                double dur = dm.Success ? double.Parse(dm.Groups[1].Value, CultureInfo.InvariantCulture) : 2.2;
                list.Add(new SubtitleCue { start = Math.Max(0, start), end = Math.Max(start + 0.25, start + Math.Max(0.3, dur)), text = txt });
            }
            return list;
        }

        public static async Task<Tuple<string, string, string>> FetchYoutubeCaptionsAsync(string videoId)
        {
            string vid = Regex.Replace(videoId ?? "", @"[^A-Za-z0-9_-]", "");
            if (string.IsNullOrEmpty(vid)) return Tuple.Create("", "", "");

            var clients = new[]
            {
                Tuple.Create("IOS", "20.10.4", "com.google.ios.youtube/20.10.4 (iPhone16,2; U; CPU iOS 18_3_2 like Mac OS X;)"),
                Tuple.Create("ANDROID", "20.10.38", "com.google.android.youtube/20.10.38 (Linux; U; Android 14) gzip"),
            };
            var ser = new JavaScriptSerializer { MaxJsonLength = 32 * 1024 * 1024 };

            foreach (var c in clients)
            {
                try
                {
                    string body = ser.Serialize(new
                    {
                        videoId = vid,
                        context = new { client = new { clientName = c.Item1, clientVersion = c.Item2, hl = "vi", gl = "VN" } }
                    });
                    string respJson;
                    using (var req = new HttpRequestMessage(HttpMethod.Post, "https://www.youtube.com/youtubei/v1/player?prettyPrint=false"))
                    {
                        req.Content = new StringContent(body, Encoding.UTF8, "application/json");
                        req.Headers.TryAddWithoutValidation("User-Agent", c.Item3);
                        using (var resp = await Http.SendAsync(req))
                        {
                            if (!resp.IsSuccessStatusCode) continue;
                            respJson = await resp.Content.ReadAsStringAsync();
                        }
                    }

                    var root = ser.DeserializeObject(respJson) as Dictionary<string, object>;
                    if (root == null || !root.ContainsKey("captions")) continue;
                    var caps = root["captions"] as Dictionary<string, object>;
                    var rend = caps != null && caps.ContainsKey("playerCaptionsTracklistRenderer") ? caps["playerCaptionsTracklistRenderer"] as Dictionary<string, object> : null;
                    var tracksArr = rend != null && rend.ContainsKey("captionTracks") ? rend["captionTracks"] as object[] : null;
                    if (tracksArr == null || tracksArr.Length == 0) continue;

                    Dictionary<string, object> best = null;
                    int bestRank = 99;
                    foreach (var item in tracksArr)
                    {
                        if (!(item is Dictionary<string, object> tr)) continue;
                        if (!tr.ContainsKey("baseUrl") || tr["baseUrl"] == null) continue;
                        string lang = tr.ContainsKey("languageCode") ? Convert.ToString(tr["languageCode"]).ToLowerInvariant() : "";
                        bool isAsr = tr.ContainsKey("kind") && string.Equals(Convert.ToString(tr["kind"]), "asr", StringComparison.OrdinalIgnoreCase);
                        int rank = (lang.StartsWith("vi") && !isAsr) ? 0
                            : lang.StartsWith("vi") ? 1
                            : (lang.StartsWith("en") && !isAsr) ? 2
                            : !isAsr ? 3
                            : lang.StartsWith("en") ? 4 : 5;
                        if (rank < bestRank) { bestRank = rank; best = tr; }
                    }
                    if (best == null) continue;

                    string bu = Convert.ToString(best["baseUrl"]);
                    string chosenLang = best.ContainsKey("languageCode") ? Convert.ToString(best["languageCode"]) : "auto";
                    string sep = bu.Contains("?") ? "&" : "?";
                    foreach (string fmtParam in new[] { "fmt=json3", "fmt=srv3", "" })
                    {
                        string u = string.IsNullOrEmpty(fmtParam) ? bu : (bu + sep + fmtParam);
                        try
                        {
                            using (var creq = new HttpRequestMessage(HttpMethod.Get, u))
                            {
                                creq.Headers.TryAddWithoutValidation("User-Agent", c.Item3);
                                using (var cresp = await Http.SendAsync(creq))
                                {
                                    if (!cresp.IsSuccessStatusCode) continue;
                                    string raw = (await cresp.Content.ReadAsStringAsync()).Trim();
                                    if (raw.Length < 40) continue;
                                    if (raw.StartsWith("{") && raw.Contains("\"events\""))
                                        return Tuple.Create("json3", raw, chosenLang);
                                    if (raw.Contains("<timedtext") || raw.Contains("<transcript") || raw.Contains("<p ") || raw.Contains("<text "))
                                        return Tuple.Create("xml", raw, chosenLang);
                                }
                            }
                        }
                        catch { }
                    }
                }
                catch { }
            }
            return Tuple.Create("", "", "");
        }

        public static async Task<List<SubtitleCue>> PrepareCuesAsync(string fmt, object raw, string lang, double currentTime = 0.0)
        {
            List<SubtitleCue> parsed;
            if (fmt == "json3") parsed = ParseYoutubeJson3(Convert.ToString(raw));
            else if (fmt == "xml") parsed = ParseTimedTextXml(Convert.ToString(raw));
            else if (fmt == "vtt") parsed = ParseWebVtt(Convert.ToString(raw));
            else if (fmt == "cues" && raw is object[] arr)
            {
                parsed = new List<SubtitleCue>();
                foreach (var it in arr)
                {
                    if (it is Dictionary<string, object> d && d.ContainsKey("text"))
                    {
                        parsed.Add(new SubtitleCue
                        {
                            start = d.ContainsKey("start") ? Convert.ToDouble(d["start"]) : 0,
                            end = d.ContainsKey("end") ? Convert.ToDouble(d["end"]) : 0,
                            text = CleanCaptionText(Convert.ToString(d["text"]))
                        });
                    }
                }
            }
            else parsed = new List<SubtitleCue>();

            var merged = MergeSubtitleCues(parsed);
            if (merged.Count == 0) return merged;

            string sample = string.Join(" ", merged.Take(6).Select(c => c.text));
            bool alreadyVi = (lang ?? "").StartsWith("vi", StringComparison.OrdinalIgnoreCase) || IsVietnameseText(sample);

            int startIdx = merged.FindIndex(c => c.end >= currentTime);
            if (startIdx < 0) startIdx = 0;
            int endIdx = Math.Min(merged.Count, startIdx + 35);
            if (!alreadyVi)
            {
                for (int i = startIdx; i < endIdx; i++)
                    merged[i].text = await TranslateToVietnameseAsync(merged[i].text);
            }

            for (int i = 0; i < merged.Count; i++)
            {
                merged[i].id = i;
                merged[i].translated = alreadyVi || (i >= startIdx && i < endIdx);
            }
            return merged;
        }

        public static string BuildControllerJs(bool enabled, double bgVolume, double rate, bool showSubtitles, bool clearAudioCache)
        {
            var ser = new JavaScriptSerializer();
            string cfgJson = ser.Serialize(new
            {
                enabled,
                bgVolume,
                rate,
                showSubtitles,
                clearAudioCache
            });
            return @"
(function(){
  const INITIAL_CFG = " + cfgJson + @";
  function postNative(payload){
    try{
      payload.__podDub = true;
      const msg = JSON.stringify(payload);
      if (window.chrome && window.chrome.webview && window.chrome.webview.postMessage) {
        window.chrome.webview.postMessage(msg);
      }
    }catch(_e){}
  }
  if (window.__podDub) { window.__podDub.configure(INITIAL_CFG); return; }
  const state = {
    enabled: !!INITIAL_CFG.enabled,
    bgVolume: typeof INITIAL_CFG.bgVolume === 'number' ? INITIAL_CFG.bgVolume : 0.18,
    rate: typeof INITIAL_CFG.rate === 'number' ? INITIAL_CFG.rate : 1.05,
    showSubtitles: INITIAL_CFG.showSubtitles !== false,
    mode: 'idle', video: null, videoKey: '', origVolume: null, isDucked: false,
    duckRestoreTimer: null, cues: [], audioCache: new Map(), pendingReq: new Set(),
    lastPlayedId: -1, playedIds: new Set(), queuedNextIdx: -1, activeAudio: null, liveQueue: [], livePlaying: false, tickTimer: null, scanTimer: null,
    domObs: null, domPollTimer: null, domCommitTimer: null, domLastRaw: '', domLastSpoken: '',
    overlayEl: null, overlayTextEl: null, overlayBadgeEl: null, lastUrl: location.href
  };
  function ensureOverlay(){
    if (state.overlayEl && document.contains(state.overlayEl)) return state.overlayEl;
    const box = document.createElement('div');
    box.id = '__pod_dub_overlay';
    box.style.cssText = 'position:fixed;left:50%;bottom:58px;transform:translateX(-50%);z-index:2147483646;max-width:min(820px,88vw);padding:10px 18px;border-radius:14px;background:rgba(12,16,24,0.84);backdrop-filter:blur(10px);border:1px solid rgba(52,211,153,0.35);box-shadow:0 10px 30px rgba(0,0,0,0.45);color:#F8FAFC;font:600 18px/1.45 ""Segoe UI"",Roboto,sans-serif;text-align:center;pointer-events:none;transition:opacity 0.18s ease;opacity:0;display:none;';
    const badge = document.createElement('div');
    badge.style.cssText = 'font-size:11px;font-weight:700;letter-spacing:0.4px;color:#34D399;margin-bottom:3px;text-transform:uppercase;';
    badge.textContent = 'Pod Lồng tiếng VI';
    const txt = document.createElement('div');
    txt.style.cssText = 'text-shadow:0 1px 3px rgba(0,0,0,0.85);';
    box.appendChild(badge); box.appendChild(txt);
    const mount = document.fullscreenElement || document.body || document.documentElement;
    if (mount) mount.appendChild(box);
    state.overlayEl = box; state.overlayBadgeEl = badge; state.overlayTextEl = txt;
    return box;
  }
  function showSubtitle(text){
    if (!state.enabled || !state.showSubtitles || !text) { hideSubtitle(); return; }
    const box = ensureOverlay();
    const mount = document.fullscreenElement || document.body;
    if (mount && box.parentNode !== mount) { try{ mount.appendChild(box); }catch(_e){} }
    state.overlayTextEl.textContent = text;
    box.style.display = 'block'; box.style.opacity = '1';
  }
  function hideSubtitle(){ if (state.overlayEl) { state.overlayEl.style.opacity = '0'; state.overlayEl.style.display = 'none'; } }
  function setDuck(active){
    const v = state.video; if (!v) return;
    if (state.duckRestoreTimer) { clearTimeout(state.duckRestoreTimer); state.duckRestoreTimer = null; }
    if (active) {
      if (!state.isDucked) { state.origVolume = typeof v.volume === 'number' ? v.volume : 1.0; state.isDucked = true; }
      try{ v.volume = Math.min(state.origVolume, Math.max(0, Math.min(1, state.bgVolume))); }catch(_e){}
    } else if (state.isDucked) {
      state.duckRestoreTimer = setTimeout(() => {
        try{ if (state.video && state.origVolume !== null) state.video.volume = state.origVolume; }catch(_e){}
        state.isDucked = false;
      }, 420);
    }
  }
  function restoreVolNow(){
    if (state.duckRestoreTimer) { clearTimeout(state.duckRestoreTimer); state.duckRestoreTimer = null; }
    if (state.isDucked && state.video && state.origVolume !== null) { try{ state.video.volume = state.origVolume; }catch(_e){} }
    state.isDucked = false;
  }
  function stopAudio(){
    if (state.activeAudio) { try{ state.activeAudio.onended = null; state.activeAudio.pause(); state.activeAudio.src = ''; }catch(_e){} state.activeAudio = null; }
    state.liveQueue = []; state.livePlaying = false;
    restoreVolNow();
  }
  function stopDomObs(){
    if (state.domObs) { try{ state.domObs.disconnect(); }catch(_e){} state.domObs = null; }
    if (state.domPollTimer) { clearInterval(state.domPollTimer); state.domPollTimer = null; }
    if (state.domCommitTimer) { clearTimeout(state.domCommitTimer); state.domCommitTimer = null; }
    state.domLastRaw = ''; state.domLastSpoken = '';
  }
  function findAuthedYtUrl(ytId){
    try{
      const entries = performance.getEntriesByType('resource') || [];
      for (let i = entries.length - 1; i >= 0; i--) {
        const n = entries[i] && entries[i].name;
        if (n && n.includes('/api/timedtext') && n.includes('v=' + ytId)) return n;
      }
    }catch(_e){}
    return '';
  }
  function deltaPhrase(prev, curr){
    const a = (prev||'').trim(), b = (curr||'').trim();
    if (!b || b === a) return '';
    if (a && b.startsWith(a)) { const r = b.slice(a.length).trim(); return r.length >= 2 ? r : ''; }
    if (a) {
      const aw = a.split(/\s+/), bw = b.split(/\s+/);
      for (let k = Math.min(aw.length, bw.length); k >= 2; k--) {
        if (aw.slice(aw.length - k).join(' ').toLowerCase() === bw.slice(0, k).join(' ').toLowerCase()) {
          const r = bw.slice(k).join(' ').trim(); return r.length >= 2 ? r : '';
        }
      }
    }
    return b;
  }
  function startYtDom(ytId, vKey){
    stopDomObs(); state.mode = 'live';
    postNative({ type: 'status', detail: 'Đang lồng tiếng trực tiếp từ phụ đề YouTube (0 token)' });
    setTimeout(async () => {
      if (!state.enabled || state.videoKey !== vKey || state.mode === 'subtitle') return;
      const au = findAuthedYtUrl(ytId); if (!au) return;
      try{
        const u = new URL(au); u.searchParams.set('fmt', 'json3');
        const txt = await (await fetch(u.toString(), { credentials: 'include' })).text();
        if (txt && txt.includes('""events""') && state.enabled && state.videoKey === vKey) {
          stopDomObs();
          postNative({ type: 'captions', format: 'json3', lang: u.searchParams.get('tlang') || u.searchParams.get('lang') || 'auto', raw: txt, videoKey: vKey });
        }
      }catch(_e){}
    }, 950);
    function readDom(){
      const segs = document.querySelectorAll('.ytp-caption-segment');
      return segs && segs.length ? Array.from(segs).map(s => (s.textContent||'').trim()).filter(Boolean).join(' ').replace(/\s+/g,' ').trim() : '';
    }
    function flush(){
      if (!state.enabled || state.videoKey !== vKey || state.mode === 'subtitle') return;
      if (state.video && (state.video.paused || state.video.ended)) return;
      const curr = readDom(); if (!curr) return;
      const d = deltaPhrase(state.domLastSpoken, curr);
      if (!d || d.length < 2) return;
      state.domLastSpoken = curr;
      postNative({ type: 'live_caption', text: d, videoKey: vKey });
    }
    function onMut(){
      if (!state.enabled || state.videoKey !== vKey || state.mode === 'subtitle') return;
      const curr = readDom(); if (!curr || curr === state.domLastRaw) return;
      state.domLastRaw = curr;
      if (state.domCommitTimer) clearTimeout(state.domCommitTimer);
      state.domCommitTimer = setTimeout(flush, /[.!?…。！？]$/.test(curr) ? 120 : 380);
    }
    const root = document.querySelector('.html5-video-player') || document.body;
    if (root && typeof MutationObserver !== 'undefined') {
      state.domObs = new MutationObserver(onMut);
      state.domObs.observe(root, { childList: true, subtree: true, characterData: true });
    }
    state.domPollTimer = setInterval(onMut, 300);
    onMut();
  }
  function pumpLive(){
    if (!state.enabled || state.livePlaying || !state.liveQueue.length) return;
    const item = state.liveQueue.shift();
    if (!item || !item.dataUrl) { pumpLive(); return; }
    state.livePlaying = true;
    const a = new Audio(item.dataUrl); state.activeAudio = a;
    try{ a.playbackRate = Math.max(0.85, Math.min(1.45, state.rate)); }catch(_e){}
    a.onplay = () => { setDuck(true); showSubtitle(item.text); };
    a.onended = () => {
      state.livePlaying = false; if (state.activeAudio === a) state.activeAudio = null;
      if (state.liveQueue.length) pumpLive();
      else { setDuck(false); setTimeout(() => { if (!state.activeAudio && !state.liveQueue.length) hideSubtitle(); }, 1200); }
    };
    a.onerror = () => { state.livePlaying = false; if (state.activeAudio === a) state.activeAudio = null; setDuck(false); pumpLive(); };
    a.play().catch(() => { state.livePlaying = false; setDuck(false); });
  }
  function findVideo(){
    const vids = Array.from(document.querySelectorAll('video'));
    let best = null, bs = -1;
    for (const v of vids) {
      const r = v.getBoundingClientRect();
      const sc = Math.max(0, r.width)*Math.max(0, r.height) + ((!v.paused && !v.ended) ? 1000000 : 0) + ((v.currentSrc || v.src) ? 50000 : 0);
      if (sc > bs) { bs = sc; best = v; }
    }
    return best;
  }
  function getYtId(){
    try{
      const u = new URL(location.href);
      if (u.hostname.includes('youtube.com')) {
        if (u.pathname === '/watch') return u.searchParams.get('v') || '';
        const m = u.pathname.match(/^\/(?:shorts|embed|live)\/([^/?#]+)/);
        if (m) return m[1];
      }
    }catch(_e){}
    return '';
  }
  async function getYtTracks(vid){
    let pr = window.ytInitialPlayerResponse;
    let tracks = pr && pr.captions && pr.captions.playerCaptionsTracklistRenderer && pr.captions.playerCaptionsTracklistRenderer.captionTracks;
    const cid = pr && pr.videoDetails && pr.videoDetails.videoId;
    if (!tracks || !tracks.length || (vid && cid && cid !== vid)) {
      try{
        const url = location.pathname.startsWith('/shorts/') ? location.href : ('https://www.youtube.com/watch?v=' + encodeURIComponent(vid));
        const html = await (await fetch(url, { credentials: 'include' })).text();
        const mk = '""captionTracks"":';
        const pos = html.indexOf(mk);
        if (pos !== -1) {
          const sub = html.slice(pos + mk.length);
          let d = 0, end = -1, inS = false, esc = false;
          for (let i = 0; i < sub.length; i++) {
            const c = sub[i];
            if (inS) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '""') inS = false; }
            else { if (c === '""') inS = true; else if (c === '[') d++; else if (c === ']') { d--; if (d === 0) { end = i + 1; break; } } }
          }
          if (end > 0) tracks = JSON.parse(sub.slice(0, end));
        }
      }catch(_e){}
    }
    return Array.isArray(tracks) ? tracks : [];
  }
  async function loadCaptions(v){
    stopDomObs();
    state.cues = []; state.audioCache.clear(); state.pendingReq.clear(); state.playedIds.clear(); state.queuedNextIdx = -1; stopAudio();
    const ytId = getYtId();
    if (ytId) {
      postNative({ type: 'status', detail: 'Đang lấy phụ đề chuẩn từ YouTube…' });
      postNative({ type: 'fetch_youtube', videoId: ytId, currentTime: (v && isFinite(v.currentTime)) ? v.currentTime : 0, videoKey: state.videoKey });
      return;
    }
    const trEls = Array.from(v.querySelectorAll('track[kind=""subtitles""], track[kind=""captions""], track:not([kind])'));
    if (trEls.length) {
      const ch = trEls.find(t => (t.srclang||'').toLowerCase().startsWith('vi')) || trEls.find(t => (t.srclang||'').toLowerCase().startsWith('en')) || trEls[0];
      if (ch && ch.src) {
        try{
          const vtt = await (await fetch(ch.src)).text();
          if (vtt && vtt.includes('-->')) { postNative({ type: 'captions', format: 'vtt', lang: ch.srclang || 'auto', raw: vtt, videoKey: state.videoKey }); return; }
        }catch(_e){
          postNative({ type: 'fetch_track_url', trackUrl: ch.src, referer: location.href, lang: ch.srclang || 'auto', videoKey: state.videoKey });
          return;
        }
      }
    }
    const tt = v.textTracks ? Array.from(v.textTracks).filter(t => !t.kind || t.kind === 'subtitles' || t.kind === 'captions') : [];
    if (tt.length) {
      const ch = tt.find(t => (t.language||'').toLowerCase().startsWith('vi')) || tt.find(t => (t.language||'').toLowerCase().startsWith('en')) || tt[0];
      if (ch) {
        if (ch.mode === 'disabled') ch.mode = 'hidden';
        await new Promise(r => setTimeout(r, 450));
        const cues = [];
        if (ch.cues) { for (let i = 0; i < ch.cues.length; i++) { const c = ch.cues[i]; if (c && c.text) cues.push({ start: c.startTime, end: c.endTime, text: c.text }); } }
        if (cues.length) { postNative({ type: 'captions', format: 'cues', lang: ch.language || 'auto', raw: cues, videoKey: state.videoKey }); return; }
      }
    }
    postNative({ type: 'no_captions', videoKey: state.videoKey });
  }
  function lookahead(startIdx){
    const endIdx = Math.min(state.cues.length - 1, startIdx + 10);
    for (let i = startIdx; i <= endIdx; i++) {
      const c = state.cues[i];
      if (!c || state.audioCache.has(c.id) || state.pendingReq.has(c.id)) continue;
      state.pendingReq.add(c.id);
      postNative({ type: 'tts_req', id: c.id, text: c.text, translated: !!c.translated, videoKey: state.videoKey });
    }
  }
  function playCue(cue, idx){
    const url = state.audioCache.get(cue.id);
    if (!url || !state.enabled || !state.video || state.video.paused) return;
    if (state.activeAudio) { try{ state.activeAudio.onended = null; state.activeAudio.pause(); }catch(_e){} state.activeAudio = null; }
    state.playedIds.add(cue.id);
    if (state.queuedNextIdx === idx) state.queuedNextIdx = -1;
    const a = new Audio(url); state.activeAudio = a;
    a.onloadedmetadata = () => {
      if (state.activeAudio !== a) return;
      let pr = state.rate;
      const nxt = state.cues[idx + 1];
      const vt = state.video ? state.video.currentTime : cue.start;
      const avail = nxt ? Math.max(1.1, nxt.start - vt - 0.05) : Math.max(2.0, cue.end - vt + 0.8);
      if (a.duration && isFinite(a.duration) && a.duration > avail) pr = Math.min(Math.max(state.rate, a.duration / avail), Math.min(1.48, state.rate * 1.35));
      try{ a.playbackRate = Math.max(0.75, Math.min(1.5, pr)); }catch(_e){}
    };
    a.onplay = () => { setDuck(true); showSubtitle(cue.text); };
    a.onended = () => {
      if (state.activeAudio === a) {
        state.activeAudio = null;
        if (state.queuedNextIdx >= 0 && state.queuedNextIdx < state.cues.length) {
          const qi = state.queuedNextIdx; const qc = state.cues[qi]; state.queuedNextIdx = -1;
          if (qc && !state.playedIds.has(qc.id) && state.audioCache.has(qc.id)) {
            const vt = state.video ? state.video.currentTime : qc.start;
            if (vt - qc.end <= 2.5) { playCue(qc, qi); return; }
          }
        }
        setDuck(false); setTimeout(() => { if (!state.activeAudio) hideSubtitle(); }, 900);
      }
    };
    a.onerror = () => { if (state.activeAudio === a) { state.activeAudio = null; setDuck(false); } };
    a.play().catch(() => setDuck(false));
  }
  function onTick(){
    if (!state.enabled) return;
    if (location.href !== state.lastUrl) { state.lastUrl = location.href; attach(true); return; }
    const v = state.video;
    if (!v || !document.contains(v)) { attach(false); return; }
    if (state.mode !== 'subtitle' || !state.cues.length || v.paused || v.ended) return;
    const t = v.currentTime;
    let idx = -1, firstAhead = -1;
    for (let i = 0; i < state.cues.length; i++) {
      const c = state.cues[i];
      if (c.start > t + 0.15) { firstAhead = i; break; }
      if (t >= c.start - 0.15 && t <= Math.max(c.end + 0.85, c.start + 2.2) && !state.playedIds.has(c.id)) { idx = i; break; }
    }
    if (idx === -1) { if (firstAhead >= 0) lookahead(firstAhead); return; }
    lookahead(idx);
    const cue = state.cues[idx];
    if (state.activeAudio) { state.queuedNextIdx = idx; return; }
    if (state.audioCache.has(cue.id)) playCue(cue, idx);
  }
  function attach(force){
    const v = findVideo();
    if (!v) { if (state.video) { stopAudio(); state.video = null; state.videoKey = ''; } postNative({ type: 'status', detail: 'Đang chờ phát video trên trang…' }); return; }
    const ytId = getYtId();
    const key = ytId ? ('yt:' + ytId) : (location.href + '|' + (v.currentSrc || v.src || 'v'));
    if (!force && state.video === v && state.videoKey === key) return;
    restoreVolNow(); state.video = v; state.videoKey = key;
    if (!v.__podDubBound) {
      v.__podDubBound = true;
      v.addEventListener('pause', () => { if (state.video === v) { if (state.activeAudio) { try{ state.activeAudio.pause(); }catch(_e){} } restoreVolNow(); } });
      v.addEventListener('play', () => { if (state.video === v && state.enabled && state.activeAudio && state.activeAudio.paused) { setDuck(true); state.activeAudio.play().catch(()=>{}); } });
      v.addEventListener('seeked', () => { if (state.video === v && state.enabled) { stopAudio(); state.playedIds.clear(); state.queuedNextIdx = -1; hideSubtitle(); if (state.mode === 'subtitle' && state.cues.length) { const idx = state.cues.findIndex(c => c.end >= (v.currentTime || 0)); if (idx >= 0) lookahead(idx); } } });
      v.addEventListener('ended', () => { if (state.video === v) { stopAudio(); hideSubtitle(); } });
    }
    loadCaptions(v);
  }
  window.addEventListener('yt-navigate-finish', () => { if (state.enabled) { state.lastUrl = location.href; setTimeout(() => attach(true), 350); } });
  window.__podDub = {
    configure(cfg){
      if (!cfg) return;
      const was = state.enabled;
      if (typeof cfg.bgVolume === 'number') state.bgVolume = cfg.bgVolume;
      if (typeof cfg.rate === 'number') state.rate = cfg.rate;
      if (typeof cfg.showSubtitles === 'boolean') { state.showSubtitles = cfg.showSubtitles; if (!state.showSubtitles) hideSubtitle(); }
      if (cfg.clearAudioCache) { state.audioCache.clear(); state.pendingReq.clear(); }
      if (typeof cfg.enabled === 'boolean') state.enabled = cfg.enabled;
      if (state.enabled && !was) {
        if (!state.tickTimer) state.tickTimer = setInterval(onTick, 150);
        if (!state.scanTimer) state.scanTimer = setInterval(() => attach(false), 1800);
        attach(true);
      } else if (!state.enabled) {
        if (state.tickTimer) { clearInterval(state.tickTimer); state.tickTimer = null; }
        if (state.scanTimer) { clearInterval(state.scanTimer); state.scanTimer = null; }
        stopDomObs(); stopAudio(); hideSubtitle(); state.mode = 'idle';
      } else if (state.enabled && state.isDucked && state.video && state.origVolume !== null) {
        try{ state.video.volume = Math.min(state.origVolume, state.bgVolume); }catch(_e){}
      }
    },
    onCuesReady(p){
      if (!state.enabled || !p || (p.videoKey && p.videoKey !== state.videoKey)) return;
      stopDomObs();
      state.cues = Array.isArray(p.cues) ? p.cues : [];
      state.audioCache.clear(); state.pendingReq.clear(); state.playedIds.clear(); state.queuedNextIdx = -1;
      state.mode = state.cues.length ? 'subtitle' : 'idle';
      if (state.cues.length && state.video) {
        const t = state.video.currentTime || 0;
        let idx = state.cues.findIndex(c => c.end >= t); if (idx < 0) idx = 0;
        lookahead(idx);
      }
    },
    onYouTubeFallbackDom(p){
      if (!state.enabled || !p || (p.videoKey && p.videoKey !== state.videoKey)) return;
      const ytId = getYtId();
      const ccBtn = document.querySelector('.ytp-subtitles-button');
      const hasCc = !!(ccBtn && ccBtn.style.display !== 'none' && ccBtn.getAttribute('aria-disabled') !== 'true');
      if (ytId && hasCc) {
        if (ccBtn.getAttribute('aria-pressed') === 'false') { try{ ccBtn.click(); }catch(_e){} }
        startYtDom(ytId, state.videoKey);
      } else {
        postNative({ type: 'no_captions', videoKey: state.videoKey });
      }
    },
    onTtsReady(p){
      if (!state.enabled || !p || (p.videoKey && p.videoKey !== state.videoKey)) return;
      state.pendingReq.delete(p.id);
      const idx = state.cues.findIndex(x => x.id === p.id);
      if (idx >= 0 && p.text) { state.cues[idx].text = p.text; state.cues[idx].translated = true; }
      if (p.dataUrl) {
        state.audioCache.set(p.id, p.dataUrl);
        if (state.audioCache.size > 85) state.audioCache.delete(state.audioCache.keys().next().value);
        if (idx >= 0 && !state.activeAudio && state.video && !state.video.paused && !state.playedIds.has(p.id)) {
          const c = state.cues[idx]; const t = state.video.currentTime || 0;
          if (t >= c.start - 0.15 && t <= Math.max(c.end + 0.85, c.start + 2.2)) playCue(c, idx);
        }
      }
    },
    onLiveAudio(p){
      if (!state.enabled || !p || !p.dataUrl) return;
      state.mode = 'live';
      if (state.liveQueue.length >= 4) state.liveQueue.shift();
      state.liveQueue.push({ text: p.text || '', dataUrl: p.dataUrl });
      pumpLive();
    }
  };
  if (state.enabled) {
    state.tickTimer = setInterval(onTick, 150);
    state.scanTimer = setInterval(() => attach(false), 1800);
    attach(true);
  }
})();";
        }
    }
}
