import { registerHooks } from 'node:module'
import { execFileSync } from 'node:child_process'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

registerHooks({
  resolve(specifier, context, next) {
    return next(specifier.startsWith('.') ? specifier + '.ts' : specifier, context)
  }
})
const [source, repo] = process.argv.slice(2)
const { resolveConfiguredGitPushTarget } = await import(pathToFileURL(join(source, 'src/shared/git/remotes/git-push-target-resolution.ts')))
const reads = new Set(['config', 'symbolic-ref', 'for-each-ref', 'remote', 'ls-remote'])
const target = await resolveConfiguredGitPushTarget(async (args) => {
  if (!reads.has(args[0])) throw new Error('Unexpected command in resolution')
  return { stdout: execFileSync('git', args, { cwd: repo, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }) }
})
process.stdout.write(JSON.stringify(target))
