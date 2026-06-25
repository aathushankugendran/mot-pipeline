# use an official lightweight python base image
FROM python:3.11-slim

# set the working directory inside the container to /app
WORKDIR /app

# copy the requirements file into the container first
# we do this before copying code so docker can cache the pip install layer
COPY requirements.txt .

# install all python dependencies inside the container
RUN pip install --no-cache-dir -r requirements.txt

# copy all the project source files into the container
COPY . .

# set the default command to show usage instructions when the container starts
# the user overrides this by passing their own arguments
CMD ["python", "track.py", "--help"]