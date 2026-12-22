// Sends the website's photos to Sanity: the marked (សធ) versions of every photo
// already in Sanity, plus the new products and categories in
// tools/photos/catalog.json. It also applies the catalog's category merges,
// its "customOrder" ticks, its photo order for the catalog products, and
// deletes the products listed in "removeProducts".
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
  const report = {photos: 0, products: 0, categories: 0, merged: 0, reordered: 0, removed: 0, skipped: []}
  const removing = new Set(catalog.removeProducts || [])
  const tx = client.transaction()

  // 1. Existing products: replace each photo with its marked version.
  const products = await client.fetch(
    `*[_type == "product" && !(_id in path("drafts.**"))]{_id, images[]{..., asset->{_id, originalFilename}}}`,
  )
  const swapped = new Map() // product id -> [{image, filename}] after the swap
  for (const product of products) {
    if (removing.has(product._id)) continue
    const entries = []
    for (const image of product.images || []) {
      entries.push({image: await swapAsset(image, report), filename: image?.asset?.originalFilename})
    }
    swapped.set(product._id, entries)
    tx.patch(product._id, (p) => p.set({images: entries.map((e) => e.image)}))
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

  // 2b. Products taken off the website for good (and any unpublished drafts of them).
  for (const id of removing) {
    if (products.some((p) => p._id === id)) report.removed += 1
    tx.delete(id)
    tx.delete(`drafts.${id}`)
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

  // 3b. Category merges: rename the kept category and move the products over.
  // The emptied category is left in place; the website hides categories with no products.
  for (const merge of catalog.categoryMerges || []) {
    tx.patch(merge.into, (p) =>
      p.set({
        name: {_type: 'localeString', en: merge.en, km: merge.km},
        key: {_type: 'slug', current: merge.key},
      }),
    )
    categoryIds[merge.key] = merge.into
    const moving = await client.fetch(
      `*[_type == "product" && !(_id in path("drafts.**")) && category._ref in $from]._id`,
      {from: merge.from},
    )
    for (const id of moving) {
      tx.patch(id, (p) => p.set({category: {_type: 'reference', _ref: merge.into}}))
      report.merged += 1
    }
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
    const flags = {customOrder: product.customOrder === true}
    tx.createIfNotExists({
      _id: product.id,
      _type: 'product',
      name: {_type: 'localeString', en: product.en[0], km: product.km[0]},
      description: {_type: 'localeText', en: product.en[1], km: product.km[1]},
      category: {_type: 'reference', _ref: categoryIds[product.cat]},
      images,
      order: product.order,
      ...flags,
    })
    if (existingIds.has(product.id)) {
      tx.patch(product.id, (p) => p.set(flags))
      // Put its photos in the catalog's order (matched by file name). Any photo
      // added later in Sanity keeps its place after these.
      const current = swapped.get(product.id) || []
      const wanted = product.photos.map(([, name]) => `${name}.jpg`)
      const rank = (entry) => {
        const i = wanted.indexOf(entry.filename)
        return i === -1 ? wanted.length : i
      }
      const sorted = [...current].sort((a, b) => rank(a) - rank(b))
      if (sorted.some((entry, i) => entry !== current[i])) {
        report.reordered += 1
        tx.patch(product.id, (p) => p.set({images: sorted.map((e) => e.image)}))
      }
    }
  }

  console.log(`${DRY ? '[dry run] ' : ''}${report.photos} photos replaced with marked versions`)
  console.log(`${report.products} new products, ${report.categories} new categories`)
  console.log(`${report.merged} products moved to a merged category, ${report.reordered} photo orders changed`)
  console.log(`${report.removed} products removed`)
  console.log(`${uploaded.size} photo files checked (Sanity keeps one copy of identical photos)`)
  if (report.skipped.length) console.log('Not found in the website folder, left as is:', report.skipped)

  if (DRY) return
  await tx.commit({visibility: 'async'})
  console.log('Done. The website shows the changes within a minute.')
}

main().catch((err) => {
  console.error(err.message || err)
  process.exit(1)
})
