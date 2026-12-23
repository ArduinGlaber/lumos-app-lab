#!/usr/bin/env python3
"""Generate a domain-neutral native Android starter using Kotlin and Jetpack Compose."""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path
from typing import Any

from validate_project import validate

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "PROJECT_SPEC.schema.json"
GENERATOR_VERSION = 1


def _require_supported_target(project: dict[str, Any]) -> None:
    target = project["target"]
    expected = {
        "platform": "android",
        "application_type": "mobile",
        "stack": "kotlin-compose",
        "frontend": "native",
        "backend": "none",
    }
    mismatches = [
        f"{key} must be {value!r} (got {target.get(key)!r})"
        for key, value in expected.items()
        if target.get(key) != value
    ]
    if mismatches:
        raise ValueError("The Kotlin/Compose starter does not support this contract: " + "; ".join(mismatches))


def _package_name(project_id: str) -> str:
    suffix = re.sub(r"[^a-z0-9]", "", project_id.lower())
    if not suffix or suffix[0].isdigit():
        suffix = "p" + suffix
    return "org.lumos.generated." + suffix


def _kotlin_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False).replace("$", r"\$")


def _kotlin_source(project: dict[str, Any], package_name: str) -> str:
    title = _kotlin_string(project["project"]["name"])
    goal = _kotlin_string(project["brief"]["user_goal"])
    return f'''package {package_name}

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private const val PROJECT_TITLE = {title}
private const val PROJECT_GOAL = {goal}

class MainActivity : ComponentActivity() {{
    override fun onCreate(savedInstanceState: Bundle?) {{
        super.onCreate(savedInstanceState)
        setContent {{
            MaterialTheme {{
                Surface(modifier = Modifier.fillMaxSize()) {{
                    StarterScreen()
                }}
            }}
        }}
    }}
}}

@Composable
private fun StarterScreen() {{
    var input by rememberSaveable {{ mutableStateOf("") }}
    val records = remember {{ mutableStateListOf<String>() }}

    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {{
        item {{ Text(PROJECT_TITLE, style = MaterialTheme.typography.headlineMedium) }}
        item {{ Text(PROJECT_GOAL, style = MaterialTheme.typography.bodyLarge) }}
        item {{
            OutlinedTextField(
                value = input,
                onValueChange = {{ input = it }},
                label = {{ Text("New entry") }},
                modifier = Modifier.fillMaxWidth(),
            )
        }}
        item {{
            Button(
                onClick = {{
                    val value = input.trim()
                    if (value.isNotEmpty()) {{
                        records.add(value)
                        input = ""
                    }}
                }},
                enabled = input.isNotBlank(),
            ) {{
                Text("Add entry")
            }}
        }}
        items(records) {{ record ->
            Card(modifier = Modifier.fillMaxWidth()) {{
                Text(record, modifier = Modifier.padding(14.dp))
            }}
        }}
    }}
}}
'''


def generate(project_path: Path, output_dir: Path) -> dict[str, Any]:
    project = validate(project_path, SCHEMA)
    _require_supported_target(project)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Refusing to generate into a non-empty directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    package_name = _package_name(project["project"]["id"])
    package_path = Path(*package_name.split("."))
    source_path = Path("app/src/main/java") / package_path / "MainActivity.kt"
    project_name = html.escape(project["project"]["name"], quote=True)
    string_resources = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<resources>\n'
        f'    <string name="app_name">{project_name}</string>\n'
        '</resources>\n'
    )
    files = {
        "settings.gradle.kts": (
            "pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }\n"
            "dependencyResolutionManagement {\n"
            "    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)\n"
            "    repositories { google(); mavenCentral() }\n"
            "}\n"
            f'rootProject.name = "{project["project"]["id"]}"\n'
            'include(":app")\n'
        ),
        "build.gradle.kts": (
            "plugins {\n"
            '    id("com.android.application") version "9.6.0" apply false\n'
            '    id("org.jetbrains.kotlin.plugin.compose") version "2.5.0" apply false\n'
            "}\n"
        ),
        "gradle.properties": (
            "org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8\n"
            "android.useAndroidX=true\n"
            "kotlin.code.style=official\n"
        ),
        "app/build.gradle.kts": (
            "plugins {\n"
            '    id("com.android.application")\n'
            '    id("org.jetbrains.kotlin.plugin.compose")\n'
            "}\n\n"
            "android {\n"
            f'    namespace = "{package_name}"\n'
            "    compileSdk = 37\n"
            "    defaultConfig {\n"
            f'        applicationId = "{package_name}"\n'
            "        minSdk = 24\n"
            "        targetSdk = 37\n"
            "        versionCode = 1\n"
            '        versionName = "0.1.0"\n'
            "    }\n"
            "    buildFeatures { compose = true }\n"
            "}\n\n"
            "dependencies {\n"
            '    implementation(platform("androidx.compose:compose-bom:2026.09.00"))\n'
            '    implementation("androidx.activity:activity-compose:1.13.1")\n'
            '    implementation("androidx.compose.ui:ui")\n'
            '    implementation("androidx.compose.ui:ui-tooling-preview")\n'
            '    implementation("androidx.compose.runtime:runtime-saveable")\n'
            '    implementation("androidx.compose.material3:material3")\n'
            '    debugImplementation("androidx.compose.ui:ui-tooling")\n'
            "}\n"
        ),
        "app/src/main/AndroidManifest.xml": (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
            "    <application\n"
            '        android:allowBackup="false"\n'
            '        android:label="@string/app_name"\n'
            '        android:theme="@android:style/Theme.Material.Light.NoActionBar">\n'
            "        <activity\n"
            '            android:name=".MainActivity"\n'
            '            android:exported="true">\n'
            "            <intent-filter>\n"
            '                <action android:name="android.intent.action.MAIN" />\n'
            '                <category android:name="android.intent.category.LAUNCHER" />\n'
            "            </intent-filter>\n"
            "        </activity>\n"
            "    </application>\n"
            "</manifest>\n"
        ),
        "app/src/main/res/values/strings.xml": string_resources,
        str(source_path): _kotlin_source(project, package_name),
        "project.json": json.dumps(project, ensure_ascii=False, indent=2) + "\n",
        "README.md": (
            f"# {project['project']['name']}\n\n"
            "Generated native Android starter using Kotlin and Jetpack Compose.\n\n"
            "Build with JDK 17, Android SDK 37 and Gradle 9.9.3: "
            "gradle :app:assembleDebug\n\n"
            "This scaffold has not been run on an emulator or physical device. "
            "Implement domain-specific requirements before release.\n"
        ),
        ".gitignore": ".gradle/\nbuild/\nlocal.properties\n.idea/\n*.iml\n",
    }
    for relative, content in files.items():
        destination = output_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")

    report = {
        "generator_version": GENERATOR_VERSION,
        "adapter_id": "kotlin-compose",
        "status": "starter_scaffold_generated",
        "project_id": project["project"]["id"],
        "package_name": package_name,
        "generated_files": sorted(files),
        "not_implemented": [
            "domain-specific business workflows",
            "persistent application data",
            "automated domain-specific tests",
            "emulator and physical-device acceptance",
            "release signing and publishing",
        ],
    }
    (output_dir / "generation-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to a Lumos project contract JSON file")
    parser.add_argument("--out", type=Path, required=True, help="Output directory")
    args = parser.parse_args()
    report = generate(args.project, args.out)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
