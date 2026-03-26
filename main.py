
from InstaDownloader import InstagramDownloader

if __name__ == "__main__":
    downloader = InstagramDownloader(
        session_id="{session_id}",
        csrf_token="{csrf_token}",
        ds_user_id="{ds_user_id}",
    )

    downloader.download_saved_reels(max_posts=200)
