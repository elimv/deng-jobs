import os
from dengbase.aws.s3_hook import S3Hook


def main():

    print(os.getenv("AWS_ACCESS_KEY_ID"))
    print(os.getenv("AWS_SECRET_ACCESS_KEY"))
    print(os.getenv("AWS_SESSION_TOKEN"))

    s3_hook = S3Hook()
    cred = s3_hook.get_credentials()

    print(cred[0])
    print(cred[1])
    print(cred[2])


if __name__ == "__main__":
    main()
