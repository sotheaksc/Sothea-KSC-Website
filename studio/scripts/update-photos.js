// Sends the website's photos to Sanity: the marked (សធ) versions of every photo
// already in Sanity, plus the new products and categories in
// tools/photos/catalog.json.
//
// Run from the studio folder:
//   npm run update-photos            (makes the changes)
//   npm run update-photos -- --dry   (only shows what it would change)
//
// Safe to run again: Sanity keeps one copy of each identical photo, existing
// names and descriptions are never changed, and new products are only created
// when they do not exist yet.

import fs from 'node:fs'
import path from 'node:path'
import {getCliClient} from 'sanity/cli'

const DRY = process.argv.includes('--dry')
const ROOT = path.resolve(process.cwd(), '..')
const IMAGES = path.join(ROOT, 'website', 'images')
const catalog = JSON.parse(
  fs.readFileSync(path.join(ROOT, 'tools', 'photos', 'catalog.json'), 'utf8'),
)

const client = getCliClient({apiVersion: '2025-02-19'})
const uploaded = new Map()

// Where a photo already in Sanity lives in the website folder, by its file name.
function localFileFor(filename) {
  if (!filename) return null
  for (const dir of ['p', '.']) {
    const file = path.join(IMAGES, dir, filename)
    if (fs.existsSync(file)) return file
  }
  return null
}

async function upload(file) {
  if (uploaded.has(file)) return uploaded.get(file)
  if (DRY) {
    const fake = `image-dry-${path.basename(file)}`
    uploaded.set(file, fake)
    return fake
  }
  const asset = await client.assets.upload('image', fs.createReadStream(file), {
    filename: path.basename(file),
  })
  uploaded.set(file, asset._id)
  return asset._id
}

// Same photo entry (key, crop, hotspot), new marked file.
async function swapAsset(image, report) {
  const file = localFileFor(image?.asset?.originalFilename)
  if (!file) {
    report.skipped.push(image?.asset?.originalFilename || '(no file name)')
    return image ? {...image, asset: {_type: 'reference', _ref: image.asset._id}} : image
  }
  const id = await upload(file)
  if (id !== image.asset._id) report.photos += 1
  return {...image, asset: {_type: 'reference', _ref: id}}
}

function newImage(id, index) {
  return {_type: 'image', _key: `img${index}`, asset: {_type: 'reference', _ref: id}}
}

async function main() {
  const report = {photos: 0, products: 0, categories: 0, skipped: []}
  const tx = client.transaction()

  // 1. Existing products: replace each photo with its marked version.
  const products = await client.fetch(
    `*[_type == "product" && !(_id in path("drafts.**"))]{_id, images[]{..., asset->{_id, originalFilename}}}`,
  )
  for (const product of products) {
    const images = []
    for (const image of product.images || []) images.push(await swapAsset(image, report))
    tx.patch(product._id, (p) => p.set({images}))
  }

  // 2. Page photos: craft photos and the shop sign.
  const settings = await client.fetch(
    `*[_id == "siteSettings"][0]{techniques[]{..., image{..., asset->{_id, originalFilename}}}, signImage{..., asset->{_id, originalFilename}}}`,
  )
  if (settings) {
    const techniques = []
    for (const tech of settings.techniques || []) {
      techniques.push(tech.image ? {...tech, image: await swapAsset(tech.image, report)} : tech)
    }
    const patch = {techniques}
    if (settings.signImage?.asset) patch.signImage = await swapAsset(settings.signImage, report)
    tx.patch('siteSettings', (p) => p.set(patch))
  }

  // 3. New categories.
  const categoryIds = {}
  const existingCats = await client.fetch(`*[_type == "category"]{_id, "key": key.current}`)
  for (const cat of existingCats) categoryIds[cat.key] = cat._id
  for (const cat of catalog.newCategories) {
    if (!categoryIds[cat.key]) report.categories += 1
    categoryIds[cat.key] = categoryIds[cat.key] || cat.id
    tx.createIfNotExists({
      _id: categoryIds[cat.key],
      _type: 'category',
      name: {_type: 'localeString', en: cat.en, km: cat.km},
      key: {_type: 'slug', current: cat.key},
      order: cat.order,
    })
  }

  // 4. New products.
  const existingIds = new Set(products.map((p) => p._id))
  for (const product of catalog.newProducts) {
    const images = []
    for (const [index, [, name]] of product.photos.entries()) {
      const file = path.join(IMAGES, 'p', `${name}.jpg`)
      if (!fs.existsSync(file)) throw new Error(`Missing photo: ${file}`)
      images.push(newImage(await upload(file), index))
    }
    if (!existingIds.has(product.id)) report.products += 1
    tx.createIfNotExists({
      _id: product.id,
      _type: 'product',
      name: {_type: 'localeString', en: product.en[0], km: product.km[0]},
      description: {_type: 'localeText', en: product.en[1], km: product.km[1]},
      category: {_type: 'reference', _ref: categoryIds[product.cat]},
      images,
      order: product.order,
    })
  }

  console.log(`${DRY ? '[dry run] ' : ''}${report.photos} photos replaced with marked versions`)
  console.log(`${report.products} new products, ${report.categories} new categories`)
  console.log(`${uploaded.size} photo files ${DRY ? 'would be' : 'were'} uploaded`)
  if (report.skipped.length) console.log('Not found in the website folder, left as is:', report.skipped)

  if (DRY) return
  await tx.commit({visibility: 'async'})
  console.log('Done. The website shows the changes within a minute.')
}

main().catch((err) => {
  console.error(err.message || err)
  process.exit(1)
})
