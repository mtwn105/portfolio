# Amit Wani — Portfolio

Personal portfolio for [amitwani.dev](https://amitwani.dev), built with HTML, CSS and JavaScript.

## Run locally

    python3 -m http.server 8080

## Deploy

Deploy the included Docker Compose file in Coolify using the `main` branch. Set the portfolio service domain to your public hostname and route it to container port `80` through the Coolify proxy.

## Content updates

The **Update portfolio feeds** GitHub Actions workflow refreshes Medium, Dev.to, the personal blog and YouTube daily at midnight IST. It commits updates to `index.html` when content changes. You can also dispatch the workflow manually.

For deployment workflows triggered by a GitHub Actions push, set the optional `FEED_PUSH_TOKEN` repository secret to a token with repository contents write access.

To refresh content locally:

    python3 scripts/update_feeds.py
