"""Patch the embedded runtime selector in current Core; fail on unexpected anchors."""
import argparse,re,shutil
from pathlib import Path

def transform(s):
    if 'BTCN2_WEB_BUILD_REVISION' in s:raise ValueError('Revision support already present; review manually')
    def replace(old,new):
        nonlocal s
        if s.count(old)!=1:raise ValueError('Anchor mismatch: '+old[:100])
        s=s.replace(old,new,1)
    # Read the embedded build marker instead of a hand-maintained version literal.
    pattern=r'const QString EMBEDDED_WEB_VERSION = QStringLiteral\("[0-9]+\.[0-9]+\.[0-9]+"\);'
    if len(re.findall(pattern,s))!=1:raise ValueError('Embedded version anchor mismatch')
    s=re.sub(pattern,lambda _:'''// BTCN2_WEB_BUILD_REVISION
const QJsonObject EMBEDDED_WEB_META = [] {
    QFile file(QStringLiteral(":/btcn2/web/_internal/version.json"));
    if (!file.open(QIODevice::ReadOnly)) return QJsonObject{};
    return QJsonDocument::fromJson(file.readAll()).object();
}();
const QString EMBEDDED_WEB_VERSION = EMBEDDED_WEB_META.value(QStringLiteral("version")).toString();
const int EMBEDDED_WEB_BUILD = EMBEDDED_WEB_META.value(QStringLiteral("build")).toInt(-1);
QString RuntimeFolder(const QString& version, int build)
{
    return build > 0 ? version + QStringLiteral("-b") + QString::number(build) : version;
}
bool ValidRuntimeIdentity(const QString& version, int build)
{
    return QRegularExpression(QStringLiteral("^(0|[1-9][0-9]{0,5})[.](0|[1-9][0-9]{0,5})[.](0|[1-9][0-9]{0,5})$")).match(version).hasMatch()
        && build >= 0 && build <= 999999;
}''',s,count=1)
    # Resources may not be registered during static initialization: use function-local statics.
    replace('const QJsonObject EMBEDDED_WEB_META = [] {','const QJsonObject& EmbeddedWebMeta()\n{\n    static const QJsonObject meta = [] {')
    replace('}();\nconst QString EMBEDDED_WEB_VERSION = EMBEDDED_WEB_META.value(QStringLiteral("version")).toString();\nconst int EMBEDDED_WEB_BUILD = EMBEDDED_WEB_META.value(QStringLiteral("build")).toInt(-1);','''    }();
    return meta;
}
QString EmbeddedWebVersion() { return EmbeddedWebMeta().value(QStringLiteral("version")).toString(); }
int EmbeddedWebBuild() { return EmbeddedWebMeta().value(QStringLiteral("build")).toInt(-1); }''')
    replace('const QString destination_root = root.filePath(EMBEDDED_WEB_VERSION);','''if (!ValidRuntimeIdentity(EmbeddedWebVersion(), EmbeddedWebBuild()) || EmbeddedWebBuild() < 1 ||
        EmbeddedWebMeta().value(QStringLiteral("api_version")).toInt() != 1) {
        return QObject::tr("Embedded Web build marker is invalid.");
    }
    const QString destination_root = root.filePath(RuntimeFolder(EmbeddedWebVersion(), EmbeddedWebBuild()));''')
    begin=s.index('QDir SelectedWebRuntime(const QDir& root)');end=s.index('} // namespace',begin)
    s=s[:begin]+'''QDir SelectedWebRuntime(const QDir& root)
{
    QFile marker(root.filePath(QStringLiteral("current.json")));
    if (marker.open(QIODevice::ReadOnly)) {
        const QJsonObject selected = QJsonDocument::fromJson(marker.readAll()).object();
        const QString version = selected.value(QStringLiteral("version")).toString();
        const int build = selected.value(QStringLiteral("build")).toInt(-1);
        const int comparison = QVersionNumber::compare(QVersionNumber::fromString(version), QVersionNumber::fromString(EmbeddedWebVersion()));
        if (ValidRuntimeIdentity(version, build) && build >= 1 &&
            (comparison > 0 || (comparison == 0 && build > EmbeddedWebBuild()))) {
            const QDir updated(root.filePath(RuntimeFolder(version, build)));
            QFile runtime_marker(updated.filePath(QStringLiteral("_internal/version.json")));
            if (QFileInfo::exists(updated.filePath(QStringLiteral("BTCN2-Web.exe"))) &&
                QFileInfo::exists(updated.filePath(QStringLiteral("_internal/public/index.html"))) &&
                runtime_marker.open(QIODevice::ReadOnly)) {
                const QJsonObject runtime = QJsonDocument::fromJson(runtime_marker.readAll()).object();
                if (runtime.value(QStringLiteral("version")).toString() == version &&
                    runtime.value(QStringLiteral("build")).toInt(-1) == build &&
                    runtime.value(QStringLiteral("api_version")).toInt() == 1) return updated;
            }
        }
    }
    return QDir(root.filePath(RuntimeFolder(EmbeddedWebVersion(), EmbeddedWebBuild())));
}
'''+s[end:]
    replace('''update->start(root.filePath(EMBEDDED_WEB_VERSION + QStringLiteral("/BTCN2-Web.exe")),
                          {QStringLiteral("--check-update"), QStringLiteral("--web-install-root"), root.absolutePath()});''','''const fs::path update_cookie = gArgs.GetPathArg("-rpccookiefile", ".cookie");
                QStringList update_args{QStringLiteral("--check-update"), QStringLiteral("--web-install-root"), root.absolutePath(),
                                        QStringLiteral("--rpc-port"), QString::number(gArgs.GetIntArg("-rpcport", BaseParams().RPCPort()))};
                if (!update_cookie.empty()) {
                    update_args << QStringLiteral("--cookie-file") << GUIUtil::PathToQString(AbsPathForConfigVal(gArgs, update_cookie));
                }
                update->start(root.filePath(RuntimeFolder(EmbeddedWebVersion(), EmbeddedWebBuild()) + QStringLiteral("/BTCN2-Web.exe")), update_args);''')
    if 'EMBEDDED_WEB_VERSION' in s:raise ValueError('Unmigrated embedded version reference')
    return s

def main():
    p=argparse.ArgumentParser();p.add_argument('core',type=Path);p.add_argument('--check',action='store_true');a=p.parse_args()
    f=a.core/'src/qt/bitcoingui.cpp';raw=f.read_bytes();s=transform(raw.decode().replace('\r\n','\n'))
    if a.check:print('Qt revision anchors OK');return
    backup=f.with_name('bitcoingui.cpp.before-build-revision');
    if backup.exists():raise SystemExit('Backup already exists')
    shutil.copy2(f,backup);f.write_bytes(s.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode());print('Qt revision patch applied; build and review diff.')
if __name__=='__main__':main()
