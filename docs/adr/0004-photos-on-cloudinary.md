# ADR 0004: Photos on Cloudinary, uploaded by the API

## Context

Products and banners need photos (BR-014, BR-015). The API is written in Python and already reduces and converts images in `helpers/image.py`. The owner considered UploadThing and Cloudinary.

## Decision

- The admin sends the photo to the API, which checks it, reduces it and uploads it to Cloudinary with the official Python library.
- The database keeps the photo's address and its Cloudinary identifier. The identifier lets us delete the old photo after a replacement.
- The keys stay in the API only.

## Rejected alternatives

- **UploadThing.** The owner's first option, simple and with 2 GB free. Its official library is only for JavaScript and TypeScript, and it does not resize images.
- **Railway volume.** No extra service. The Hobby plan limits it to [5 GB per service](https://docs.railway.com/reference/pricing/plans), and backups and fast delivery of the photos would be on us.

## Consequences

- The free plan gives 25 credits per month, shared by storage, traffic and transformations. The photo arrives already reduced, so traffic is the main cost.
- If Cloudinary is down during an upload, the product keeps its previous photo and the admin sees the error. If it is down for reading, the store opens without photos.
- An old photo whose deletion failed takes up space without anyone noticing. Log that failure.
