from mcpilot.orchestrator.notes import build_deploy_notes


def test_notes_include_required_fields() -> None:
    notes = build_deploy_notes(
        {
            "timestamp_utc": "2026-02-21T12:00:00Z",
            "env": "staging",
            "ref": "main",
            "sha": "abcdef123456",
            "registry_uri": "registry.example.com/team/app",
            "image_tag": "abcdef12",
            "image_digest": "sha256:123",
            "deploy_method": "helm",
            "cluster_context": "staging-cluster",
            "namespace": "staging",
            "applied": ["Deployment", "Service"],
            "rollout_summary": "ok",
            "links": {
                "pipeline_url": "https://gitlab.example.com/pipeline/1",
                "mr_url": "https://gitlab.example.com/mr/2",
                "release_url": "https://gitlab.example.com/release/v1",
            },
        }
    )

    assert "Timestamp (UTC): 2026-02-21T12:00:00Z" in notes
    assert "Image digest: sha256:123" in notes
    assert "Deploy method: helm" in notes
    assert "Pipeline URL:" in notes
    assert "Release URL:" in notes
