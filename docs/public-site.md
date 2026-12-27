# Public informational site and OAuth branding

The static source is in `public-site/`. Review the privacy disclosures and
terms, confirm the public support mailbox is monitored and establish a secure
manual process for requests before enabling beta. These are project-specific
demo disclosures, not a legal compliance certification.

## Deployment status (27 December 2026)

The homepage and both policy pages were published and verified in the earlier
deployment session. The OAuth audience was set External / In production; Google
showed branding verification remained outstanding and sensitive/restricted scope
verification was not required. Links are displayed in the app sign-in/assent
interface. Instructions below are for a new deployment, not a need to republish
or change the existing configuration.

## Publish only the public-site directory

From the existing deployment branch, commit this patch, then verify that there
is no existing gh-pages branch before the first publication:

```powershell
git ls-remote --heads origin gh-pages
```

If empty, publish the isolated static tree without force-pushing:

```powershell
git subtree push --prefix public-site origin gh-pages
```

In GitHub repository Settings > Pages, choose Deploy from a branch,
`gh-pages`, `/(root)`, then Save. If an existing Pages configuration or
branch is found, stop and inspect it rather than overwriting it.

After deployment, open the homepage and both linked policies in a signed-out
browser. Expected URLs (use only once verified live):
- https://tanmaychaudhary30.github.io/AnnRaksha-AI/
- https://tanmaychaudhary30.github.io/AnnRaksha-AI/privacy.html
- https://tanmaychaudhary30.github.io/AnnRaksha-AI/terms.html

In Google Auth Platform Branding, add the site host as an authorized domain if
Google accepts it, then enter the verified URLs as homepage, privacy and terms.
Retain the existing Streamlit domain and OAuth callback. Google may require
Search Console proof for the relevant domain(s), including the Streamlit callback
host. Do not claim ownership of the parent domains github.io or streamlit.app,
and do not invent a verification token. If Google rejects the hosted subdomain
or requests proof you cannot provide, keep restricted access and consider a
domain you control. The site itself does not change OAuth or public beta mode.

For Google branding and verification see:
- https://support.google.com/cloud/answer/15549049
- https://support.google.com/cloud/answer/13807376
- https://support.google.com/cloud/answer/13806988

For Pages see https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site.

After the site is verified live, link the policy and terms from the live app's
pre-sign-in and beta consent screens as part of final release work. Keep
`ANNRAKSHA_ACCESS_MODE=restricted` until OAuth, privacy, quota and live acceptance
checks in [public-beta.md](public-beta.md) pass.
