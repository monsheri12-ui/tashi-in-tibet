// Publish the exact Pages artifact returned by the upload step in this job.
module.exports = async function publish({ github, context, core }) {
  const artifactId = Number(process.env.PAGES_ARTIFACT_ID);
  if (!Number.isSafeInteger(artifactId) || artifactId <= 0) {
    throw new Error('The Pages upload did not return an artifact ID.');
  }
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const oidcToken = await core.getIDToken();
  core.setSecret(oidcToken);
  let deployment;
  for (let attempt = 1; attempt <= 6; attempt++) {
    try {
      const response = await github.request('POST /repos/{owner}/{repo}/pages/deployments', {
        ...context.repo,
        artifact_id: artifactId,
        pages_build_version: context.sha,
        oidc_token: oidcToken
      });
      deployment = response.data;
      break;
    } catch (error) {
      if (![404, 422].includes(error.status) || attempt === 6) {
        throw new Error('Pages rejected artifact ' + artifactId + ' (HTTP ' + (error.status || 'unknown') + ').');
      }
      await wait(5000);
    }
  }
  core.setOutput('page_url', deployment.page_url);
  const terminal = new Set(['deployment_failed', 'deployment_content_failed', 'deployment_cancelled', 'deployment_lost']);
  const deadline = Date.now() + 10 * 60 * 1000;
  let previous;
  while (Date.now() < deadline) {
    const { data } = await github.request('GET /repos/{owner}/{repo}/pages/deployments/{deploymentId}', {
      ...context.repo,
      deploymentId: deployment.id || context.sha
    });
    if (data.status !== previous) core.info('Pages deployment ' + (deployment.id || context.sha) + ' – ' + data.status);
    if (data.status === 'succeed') return;
    if (terminal.has(data.status)) throw new Error('Pages returned ' + data.status + '.');
    previous = data.status;
    await wait(5000);
  }
  throw new Error('Timed out waiting for the Pages deployment.');
};
