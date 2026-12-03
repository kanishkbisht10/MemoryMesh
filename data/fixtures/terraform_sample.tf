resource "aws_instance" "server_b" {
  service_name   = "ServerB"
  python_version = "Python 3.12"
  instance_type  = "c6i.xlarge"
  tags = {
    Environment = "prod"
  }
}
