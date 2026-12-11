"""Run interactively in your Terminal. Never prints the API key or contacts a service."""
import argparse, getpass, os, tempfile
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--key-file',type=Path,required=True)
    args=parser.parse_args()
    key=getpass.getpass('Paste your NEW OpenAI API key (hidden): ').strip()
    if not key or any(c.isspace() for c in key):
        raise SystemExit('Empty key or whitespace; nothing saved.')
    path=args.key_file.expanduser().absolute()
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,tmp=tempfile.mkstemp(prefix='.key-',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as stream:
            stream.write(key)
        os.chmod(tmp,0o600)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    print('Key saved locally with owner-only permissions. No API request was made.')

if __name__=='__main__':main()
