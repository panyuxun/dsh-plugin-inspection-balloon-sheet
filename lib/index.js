/**
 * DeepSeek Harness bundle entry for inspection-balloon-sheet.
 *
 * Registers the packaged skill through the public skills service. Discovery is
 * side-effect free: no Python is executed and nothing is uploaded until the
 * skill is actually used on the user's drawings.
 */
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

export const name = 'inspection-balloon-sheet'
export const inject = ['skills']

const PROVIDER_NAME = 'inspection-balloon-sheet'
const SKILL_NAME = 'inspection-balloon-sheet'
export const BUNDLED_SKILL_RANK = 600
const SKILL_DIR_URL = new URL('../skill/', import.meta.url)
const SKILL_BODY_URL = new URL('./SKILL.md', SKILL_DIR_URL)
const SKILL_DIR_PATH = fileURLToPath(SKILL_DIR_URL).replace(/[\\/]$/, '')
const DESCRIPTION =
  '把机械零件图纸 PDF 做成「检验气泡图 + 可编辑 Excel 检验表 + A3 打印版 PDF」三件套：用程序在图上定位可追溯的编号气泡，按上表下文版式生成逐项检验表（图纸标注、公差范围、下限/上限、量具、检测数据、自动 OK/NG 判定）。当用户要首件检验表、检验作业指导书、气泡图或批量同系列图纸检验资料时使用。'

export function stripFrontmatter(text) {
  const normal = text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n')
  if (normal.startsWith('---\n')) {
    const end = normal.indexOf('\n---\n', 4)
    if (end !== -1) return normal.slice(end + 5).replace(/^\n+/, '')
  }
  return normal
}

/**
 * @param {{ skills: { registerProvider: (factory: Function) => Function } }} ctx
 */
export function apply(ctx) {
  const provider = {
    name: PROVIDER_NAME,
    async list() {
      return [
        {
          name: SKILL_NAME,
          description: DESCRIPTION,
          invocation: { modelInvocable: true, userInvocable: true },
          source: 'bundled',
          provider: PROVIDER_NAME,
          resourceBase: { kind: 'directory', path: SKILL_DIR_PATH },
          rank: BUNDLED_SKILL_RANK,
          locator: { file: 'SKILL.md' },
        },
      ]
    },
    async get(candidate) {
      if (!candidate || candidate.name !== SKILL_NAME) {
        throw new Error(`未知技能：${candidate?.name ?? '(空)'}`)
      }
      const raw = await readFile(SKILL_BODY_URL, 'utf8')
      return {
        name: SKILL_NAME,
        description: candidate.description ?? DESCRIPTION,
        invocation: candidate.invocation ?? { modelInvocable: true, userInvocable: true },
        source: 'bundled',
        provider: PROVIDER_NAME,
        resourceBase: candidate.resourceBase ?? { kind: 'directory', path: SKILL_DIR_PATH },
        content: stripFrontmatter(raw),
        metadata: { version: '1.0.0', category: 'quality-inspection' },
      }
    },
  }
  return ctx.skills.registerProvider(() => provider)
}
