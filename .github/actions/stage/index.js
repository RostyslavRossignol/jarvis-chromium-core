// Adapted from ungoogled-chromium-windows .github/actions/stage/index.js (BSD-3): our paths, artifact names and package.
import * as core from '@actions/core';
import * as io from '@actions/io';
import * as exec from '@actions/exec';
import { DefaultArtifactClient } from '@actions/artifact';
import * as glob from '@actions/glob';

const BUILD_TIMEOUT_EXIT_CODE = 124;
const ROOT = 'C:\\jcc';
const STATE = 'build-state';
const PACKAGE = 'jarvis-chromium-core-windows-x64';

async function upload(artifact, name, files, rootDir) {
    for (let i = 0; i < 5; ++i) {
        try { await artifact.deleteArtifact(name); } catch (e) { /* none yet */ }
        try {
            await artifact.uploadArtifact(name, files, rootDir, {retentionDays: 7, compressionLevel: 0});
            return;
        } catch (e) {
            console.error(`Upload artifact failed: ${e}`);
            await new Promise(r => setTimeout(r, 10000));
        }
    }
    throw new Error(`Could not upload ${name}`);
}

async function run() {
    process.on('SIGINT', function() {});
    const finished = core.getBooleanInput('finished', {required: true});
    const fromArtifact = core.getBooleanInput('from_artifact', {required: true});
    const major = core.getInput('major', {required: true});
    if (!/^\d+$/.test(major)) throw new Error(`major is not a number: ${major}`);
    console.log(`core: ${major}, finished: ${finished}, artifact: ${fromArtifact}`);
    if (finished) {
        core.setOutput('finished', true);
        return;
    }

    const artifact = new DefaultArtifactClient();
    if (fromArtifact) {
        await exec.exec(process.execPath, [`${import.meta.dirname}\\download.js`, STATE, `${ROOT}\\build`]);
        await exec.exec('7z', ['x', `${ROOT}\\build\\artifacts.zip`, `-o${ROOT}\\build`, '-y']);
        await io.rmRF(`${ROOT}\\build\\artifacts.zip`);
    }

    await exec.exec('python', ['-m', 'pip', 'install', 'httplib2==0.22.0', 'clang==21.1.7'], {cwd: ROOT, ignoreReturnCode: true});
    // The end of the build's output is kept: a failed stage says why in its annotation, which anyone may read (the log needs a sign-in).
    let tail = '';
    // Every compile error of the stage is kept besides: the canary compiles in batches, and an earlier batch's errors are long out of
    // the tail when the last one ends (it hid a second broken source of 141 and 142).
    const said = new Set();
    const listen = () => {
        let rest = '';
        return data => {
            tail = (tail + data.toString()).slice(-6000);
            const lines = (rest + data.toString()).split(/\r?\n/);
            rest = lines.pop().slice(-4000);
            for (const line of lines) if (/: (fatal )?error:|^ERROR |^FAILED: /.test(line) && said.size < 400) said.add(line.slice(0, 260));
        };
    };
    const retCode = await exec.exec('python', ['build.py', major, '--ci', '-j', '2'],
        {cwd: ROOT, ignoreReturnCode: true, listeners: {stdout: listen(), stderr: listen()}});
    if (retCode === 0) {
        core.setOutput('finished', true);
        const globber = await glob.create(`${ROOT}\\build\\jarvis-chromium-core_*`, {matchDirectories: false});
        await upload(artifact, PACKAGE, await globber.glob(), `${ROOT}\\build`);
    } else if (retCode === BUILD_TIMEOUT_EXIT_CODE) {
        await new Promise(r => setTimeout(r, 5000));
        await exec.exec('7z', ['a', '-tzip', `${ROOT}\\artifacts.zip`, `${ROOT}\\build\\src`, '-mx=3', '-mtc=on'], {ignoreReturnCode: true});
        await upload(artifact, STATE, [`${ROOT}\\artifacts.zip`], ROOT);
        core.setOutput('finished', false);
    } else {
        const lines = tail.split(/\r?\n/).filter(line => line.trim());
        const errors = lines.filter(line => /error|FAILED|fatal|Traceback|Exception|rejects|not found|cannot/i.test(line)).slice(-25);
        if (said.size) core.error(`Compile errors (${said.size}):\n${[...said].join('\n').slice(0, 30000)}`);
        core.error(`Errors:\n${errors.join('\n').slice(-3000)}`);
        core.error(`Last lines:\n${lines.slice(-30).join('\n').slice(-3500)}`);
        throw new Error(`Build failed with exit code ${retCode}`);
    }
}

run().catch(err => core.setFailed(err.message));
