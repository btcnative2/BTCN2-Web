import importlib.util,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'qt-integration/apply-build-revision.py'
spec=importlib.util.spec_from_file_location('qt_revision',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
FIXTURE='''#ifdef BTCN2_EMBEDDED_WEB
namespace {
const QString EMBEDDED_WEB_VERSION = QStringLiteral("0.9.5");
const QString EMBEDDED_WEB_PREFIX = QStringLiteral(":/btcn2/web");
QString ExtractEmbeddedWeb(const QDir& root)
{
    const QString destination_root = root.filePath(EMBEDDED_WEB_VERSION);
}
QDir SelectedWebRuntime(const QDir& root)
{
    return QDir(root.filePath(EMBEDDED_WEB_VERSION));
}
} // namespace
                update->start(root.filePath(EMBEDDED_WEB_VERSION + QStringLiteral("/BTCN2-Web.exe")),
                          {QStringLiteral("--check-update"), QStringLiteral("--web-install-root"), root.absolutePath()});
'''
class QtPatchTest(unittest.TestCase):
 def test_transform(self):
  s=m.transform(FIXTURE);self.assertIn('EmbeddedWebBuild()',s);self.assertIn('build > EmbeddedWebBuild()',s);self.assertIn('--cookie-file',s);self.assertIn('BTCN2_WEB_BUILD_REVISION',s);self.assertNotIn('EMBEDDED_WEB_VERSION',s)
  with self.assertRaises(ValueError):m.transform(s)
 def test_missing_anchor(self):
  with self.assertRaises(ValueError):m.transform(FIXTURE.replace('update->start','something_else'))
if __name__=='__main__':unittest.main()
