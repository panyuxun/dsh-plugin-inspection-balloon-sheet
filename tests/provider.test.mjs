import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join, relative, sep } from 'node:path'
import {
  apply, inject, name, stripFrontmatter, BUNDLED_SKILL_RANK,
} from '../lib/index.js'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')

function mount() {
  let provider
  const ctx = {
    skills: {
      registerProvider(factory) {
        provider = factory({})
        return () => { provider = undefined }
      },
    },
  }
  const dispose = apply(ctx)
  return { provider, dispose }
}

function walk(dir, out = []) {
  for (const entry of readdirSync(dir)) {
    if (entry === '__pycache__' || entry === 'node_modules') continue
    const p = join(dir, entry)
    if (statSync(p).isDirectory()) walk(p, out)
    else out.push(p)
  }
  return out
}

test('bundle entry uses the named-export plugin form and declares the skills service', () => {
  assert.equal(name, 'inspection-balloon-sheet')
  assert.deepEqual(inject, ['skills'])
  assert.equal(typeof apply, 'function')
  const manifest = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'))
  assert.equal(manifest.type, 'module')
  assert.equal(manifest.exports['.'], './lib/index.js')
  assert.equal(manifest.exports['./icon'], './icon.svg')
  assert.equal(manifest.exports['./locale/*.json'], './locale/*.json')
  assert.equal(manifest.dsh.bundle.patch, 'cordis.patch.yml')
  assert.equal(manifest.engines.dsh, '^0.3.0-rc.4')
  for (const file of ['icon.svg', 'cordis.patch.yml', 'locale/zh.json', 'locale/en.json', 'README.md', 'skill/SKILL.md']) {
    assert.ok(existsSync(join(root, file)), file)
  }
  for (const locale of ['zh', 'en']) {
    const meta = JSON.parse(readFileSync(join(root, 'locale', `${locale}.json`), 'utf8')).meta
    assert.ok(meta.title.length >= 4, `${locale} title`)
    assert.ok(meta.description.length >= 40, `${locale} description`)
    assert.match(meta.description, /不|not |cannot|does not/i, `${locale} description should state a limitation`)
  }
})

test('registerProvider returns the bundled candidate with the packaged skill directory', async () => {
  const { provider, dispose } = mount()
  assert.equal(typeof dispose, 'function')
  assert.equal(provider.name, 'inspection-balloon-sheet')
  const list = await provider.list()
  assert.equal(list.length, 1)
  const candidate = list[0]
  assert.equal(candidate.name, 'inspection-balloon-sheet')
  assert.equal(candidate.provider, provider.name)
  assert.equal(candidate.source, 'bundled')
  assert.equal(candidate.rank, BUNDLED_SKILL_RANK)
  assert.equal(candidate.rank, 600)
  assert.deepEqual(candidate.invocation, { modelInvocable: true, userInvocable: true })
  assert.equal(candidate.resourceBase.kind, 'directory')
  assert.equal(candidate.resourceBase.path, join(root, 'skill'))
  for (const rel of [
    'scripts/make_deliverables.py', 'scripts/place2.py', 'scripts/verify_sheet.py',
    'assets/demo_drawing.pdf', 'assets/balloons.example.json',
    'assets/check_sheet.example.json', 'assets/make_demo.py', 'requirements.txt',
  ]) {
    assert.ok(existsSync(join(candidate.resourceBase.path, rel)), rel)
  }
})

test('get loads the packaged skill body without frontmatter', async () => {
  const { provider } = mount()
  const [candidate] = await provider.list()
  const skill = await provider.get(candidate)
  assert.equal(skill.name, 'inspection-balloon-sheet')
  assert.equal(skill.content.startsWith('---'), false)
  assert.match(skill.content, /^# 图纸 → 检验气泡图 \+ 检验表/m)
  assert.match(skill.content, /make_deliverables\.py/)
  assert.match(skill.content, /verify_sheet\.py/)
  assert.match(skill.content, /绝不猜/)
  assert.match(skill.content, /不代表图纸抄录/)
  assert.equal(skill.metadata.version, '1.0.0')
  assert.equal(skill.invocation.modelInvocable, true)
  assert.equal(skill.resourceBase.path, join(root, 'skill'))
  assert.equal('rank' in skill, false)
})

test('unknown candidate is rejected', async () => {
  const { provider } = mount()
  await assert.rejects(() => provider.get({ name: 'not-this-skill' }), /未知技能/)
  await assert.rejects(() => provider.get(null), /未知技能/)
})

test('frontmatter stripper keeps content and tolerates BOM/CRLF', () => {
  const text = '\uFEFF---\r\nname: x\r\ndescription: y\r\n---\r\n\r\n# Body\r\nrest'
  assert.equal(stripFrontmatter(text), '# Body\nrest')
  assert.equal(stripFrontmatter('plain'), 'plain')
})

test('publishable inspection package contains no private paths, credentials or real-part samples', () => {
  const scanAll = []
  for (const entry of ['lib', 'skill', 'locale', 'icon.svg', 'README.md', 'README.en.md', 'CHANGELOG.md', 'package.json', 'cordis.patch.yml']) {
    const p = join(root, entry)
    if (statSync(p).isDirectory()) scanAll.push(...walk(p))
    else scanAll.push(p)
  }
  assert.ok(scanAll.length >= 15)
  for (const file of scanAll) {
    const rel = relative(root, file).split(sep).join('/')
    if (file.endsWith('.pdf') || file.endsWith('.png')) continue // binary; synthesized separately, see below
    const text = readFileSync(file, 'utf8')
    assert.doesNotMatch(text, /C:\\\\Users|C:\/Users|C:\\Users|D:\\DSH|dsh-runtimes/i, rel)
    // 泛化识别原内部环境路径、内部图号、内网地址与数据库实例号。
    assert.doesNotMatch(text, /\bY\d{2,3}(?:-\d{2,3}){2,3}[A-Z]{2,}\b|\bAIS\d{10,}\b|172\.16\.\d+\.\d+/, rel)
    assert.doesNotMatch(text, /(密码|password|api[_-]?key|secret)\s*[:=]\s*['"]?[^\s'"`]/i, rel)
    assert.doesNotMatch(text, /kb_query|液压缸标准知识库|样册知识库|金蝶/, rel)
  }
  // No real production previews / delivered workbooks in the distributable skill.
  for (const file of walk(join(root, 'skill'))) {
    const rel = relative(root, file).split(sep).join('/')
    assert.doesNotMatch(rel, /__pycache__|\.pyc$|_spec_tuned\.json$|_检验表\.xlsx$|_检验气泡图\.pdf$/i, rel)
  }
})

test('synthetic fixture assets carry explicit non-production markers', () => {
  const assets = join(root, 'skill', 'assets')
  const balloons = JSON.parse(readFileSync(join(assets, 'balloons.example.json'), 'utf8'))
  const specText = readFileSync(join(assets, 'check_sheet.example.json'), 'utf8')
  const spec = JSON.parse(specText)
  assert.equal(Array.isArray(balloons), true)
  assert.equal(balloons.length, 4)
  assert.deepEqual(balloons.map(b => b[0]), [1, 2, 3, 4])
  assert.equal(spec.part.drawing, 'DEMO-001')
  assert.match(spec.part.name, /合成演示零件（非真实图纸）/)
  assert.equal(spec.items.length, 4)
  assert.match(specText, /合成/)
  const readme = readFileSync(join(root, 'README.md'), 'utf8')
  assert.match(readme, /合成演示图纸/)
  assert.match(readme, /verify_sheet\.py.*全 PASS.*不能证明|不能证明尺寸公差抄读正确/)
})
