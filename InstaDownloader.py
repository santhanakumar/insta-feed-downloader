import requests
import os
import time

class InstagramDownloader:
    def __init__(self, session_id, csrf_token, ds_user_id, output_dir="saved_reels"):
        self.output_dir = output_dir
        self.downloaded = self._load_downloaded()  # load existing files on startup

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "X-CSRFToken": csrf_token,
            "X-IG-App-ID": "936619743392459",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": "https://www.instagram.com/",
            "Origin": "https://www.instagram.com",
        })
        self.session.cookies.update({
            "sessionid": session_id,
            "csrftoken": csrf_token,
            "ds_user_id": ds_user_id,
        })

    def _load_downloaded(self):
        """Build a set of already-downloaded shortcodes from existing files."""
        os.makedirs(self.output_dir, exist_ok=True)
        downloaded = set()
        for fname in os.listdir(self.output_dir):
            if fname.endswith(".mp4"):
                # Strip suffix like _1, _2 for carousel items → base shortcode
                code = fname.replace(".mp4", "").rsplit("_", 1)
                code = code[0] if (len(code) == 2 and code[1].isdigit()) else code[0]
                downloaded.add(code)
        print(f"Found {len(downloaded)} already-downloaded shortcodes.")
        return downloaded

    def _is_downloaded(self, code, index=None):
        """Check if a specific file already exists."""
        filename = f"{code}_{index}.mp4" if index is not None else f"{code}.mp4"
        filepath = os.path.join(self.output_dir, filename)
        return os.path.exists(filepath)

    def _mark_downloaded(self, code):
        """Add shortcode to the in-memory set."""
        self.downloaded.add(code)

    def get_saved_posts(self, max_posts=50):
        url = "https://www.instagram.com/api/v1/feed/saved/posts/"
        posts = []
        next_max_id = None

        while len(posts) < max_posts:
            params = {"num_results": 20}
            if next_max_id:
                params["max_id"] = next_max_id

            response = self.session.get(url, params=params)

            if response.status_code != 200:
                print(f"Error {response.status_code}: {response.text}")
                break

            data = response.json()
            items = data.get("items", [])
            if not items:
                break

            for item in items:
                post = item.get("media", item)
                posts.append(post)

            next_max_id = data.get("next_max_id")
            if not next_max_id:
                break

            print(f"Fetched {len(posts)} posts so far...")
            time.sleep(1.5)

        return posts

    def extract_video_url(self, post):
        media_type = post.get("media_type")

        if media_type == 2:
            versions = post.get("video_versions", [])
            if versions:
                return versions[0]["url"]

        elif media_type == 8:
            urls = []
            for carousel_item in post.get("carousel_media", []):
                if carousel_item.get("media_type") == 2:
                    versions = carousel_item.get("video_versions", [])
                    if versions:
                        urls.append(versions[0]["url"])
            return urls

        return None

    def download_video(self, url, filename):
        filepath = os.path.join(self.output_dir, filename)

        response = self.session.get(url, stream=True)
        response.raise_for_status()

        total = int(response.headers.get("content-length", 0))
        downloaded = 0

        with open(filepath, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct = downloaded / total * 100
                    print(f"\r  Downloading: {pct:.1f}%", end="", flush=True)

        print(f"\r  Saved: {filepath}          ")

    def download_saved_reels(self, max_posts=50):
        print("Fetching saved posts...")
        posts = self.get_saved_posts(max_posts=max_posts)
        print(f"\nFound {len(posts)} saved posts\n")

        video_count = 0
        skip_count = 0

        for post in posts:
            media_type = post.get("media_type")
            post_id = post.get("pk") or post.get("id", "unknown")
            code = post.get("code", post_id)

            if media_type == 2:
                if self._is_downloaded(code):
                    print(f"  [SKIP] {code}.mp4 already exists")
                    skip_count += 1
                    continue

                url = self.extract_video_url(post)
                if url:
                    video_count += 1
                    filename = f"{code}.mp4"
                    print(f"[{video_count}] Reel: {filename}")
                    self.download_video(url, filename)
                    self._mark_downloaded(code)
                    time.sleep(1)

            elif media_type == 8:
                urls = self.extract_video_url(post)
                if urls:
                    for i, url in enumerate(urls, start=1):
                        if self._is_downloaded(code, index=i):
                            print(f"  [SKIP] {code}_{i}.mp4 already exists")
                            skip_count += 1
                            continue

                        video_count += 1
                        filename = f"{code}_{i}.mp4"
                        print(f"[{video_count}] Carousel video: {filename}")
                        self.download_video(url, filename)
                        self._mark_downloaded(code)
                        time.sleep(1)

        print(f"\n✅ Done! Downloaded {video_count} new videos, skipped {skip_count} already existing.")
