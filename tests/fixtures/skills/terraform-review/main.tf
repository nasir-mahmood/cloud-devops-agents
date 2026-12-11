terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}

variable "db_password" {
  default = "SuperSecret123!"
}

variable "subnets" {
  type    = list(string)
  default = ["a", "b"]
}

resource "aws_security_group" "web" {
  name = "web"
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "app" {
  count         = length(var.subnets)
  ami           = "ami-12345678"
  instance_type = "t3.micro"
}

output "db_password" {
  value = var.db_password
}
