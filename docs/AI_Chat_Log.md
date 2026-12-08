# AI Chat Log

**Tool:** Claude (Anthropic), used through a Claude project  
**Student:** Adrian  
**Date:** 8 December 2026

This log documents how I used AI during the development of this CA. I used Claude as a supporting tool when I needed help with certain implementation tasks, code improvements and troubleshooting. The project development, hardware setup, testing, configuration and deployment were carried out by me.

## Summary
Claude helped me with some parts of the code, particularly the dashboard and deployment configurations, and assisted me with troubleshooting during deployment. The sensor and buzzer drivers were reused from my own earlier SmartBed project. I was responsible for the overall development of the project, wiring the hardware, configuring and testing the Raspberry Pi, setting up AWS and the domain, and making sure the complete system worked.

## Stages

### 1. Planning and project setup
I decided to develop a smart cookie dry box for my IoT CA, building on some of the experience and components from my previous SmartBed project. I selected the hardware components: DHT22, FSR402 connected through an MCP3008, and a buzzer. I also decided to use MQTT for communication between the Raspberry Pi and the server.

I planned the project structure and development process myself. I chose to separate the application into a `server` and `hardware` directory and decided to develop the website first before integrating the physical hardware.

I used Claude occasionally to discuss architectural decisions and get suggestions about MQTT communication and security.

### 2. Backend development (`server/`)
I developed the server application using FastAPI. This included setting up the application structure, database, authentication, MQTT communication, API endpoints and data processing.

Claude assisted with some implementation tasks and code generation, particularly when working on individual backend components. I integrated these components into the application, configured the environment, ran everything locally and tested the functionality.

I also created my user and device and checked that the application handled the information correctly.

### 3. Dashboard development
I worked on the dashboard using my previous SmartBed dashboard as a reference for the general layout and functionality. My aim was to create a more professional interface suitable for the cookie dry box rather than directly reuse the previous design.

I used Claude to help with some of the dashboard code, including styling and templates. I worked on integrating the dashboard with the backend and tested it using sensor data.

During testing, I identified a problem with the temperature chart not displaying correctly and worked through the issue until the chart axes were configured properly.

### 4. Raspberry Pi and hardware (`hardware/`)
I handled the physical hardware setup and integration myself.

I reused three drivers from my previous SmartBed project:
- `sensors/dht22.py`
- `sensors/fsr402.py`
- `actuators/buzzer.py`

These were components I had already developed and tested in my earlier project.

I wired the DHT22, FSR402, MCP3008 and buzzer to the Raspberry Pi, configured the Raspberry Pi environment, installed the required dependencies and set up the application to communicate with the MQTT broker.

Claude helped me with some parts of the main application code, but I was responsible for getting it running on the actual hardware and checking that the sensors, buzzer and MQTT communication worked correctly.

### 5. Testing and troubleshooting
I carried out the integration testing myself, connecting the Raspberry Pi, MQTT broker and web application. During this process, I encountered several issues which I investigated and resolved, sometimes using Claude for guidance.

Some examples were:

- **MQTT communication:** The Raspberry Pi was publishing readings, but the website was not displaying them. I investigated the broker configuration and discovered that another Mosquitto instance was running on Windows. I corrected the server configuration to use the broker on my PC's hotspot IP.
- **Buzzer alarm:** The buzzer kept activating because the room humidity was around 72%, above the original 60% threshold. I investigated the behaviour and changed the threshold to 85%.
- **Dashboard chart:** The temperature line was not appearing correctly. I investigated the chart configuration and corrected the axis settings in `dashboard.js`.

After addressing these issues, I tested the complete system again to verify that the hardware and website were communicating correctly.

### 6. AWS deployment
I carried out the cloud infrastructure setup and deployment myself.

This included:
- Creating my AWS account and launching an EC2 instance with encrypted storage.
- Configuring the security group and Elastic IP.
- Purchasing the domain `drybox-adrian.online` through Porkbun and configuring DNS.
- Connecting to the EC2 instance and configuring the server.
- Setting up the application service, Nginx and Let's Encrypt SSL certificate.
- Configuring Mosquitto with TLS, password authentication and ACLs.

Claude was useful as a reference when I needed help with some deployment configuration files and commands, as well as troubleshooting certain problems. However, I executed the commands, configured the services and verified the deployment myself.

I checked that anonymous MQTT connections were refused and that the Raspberry Pi was successfully communicating with the deployed application through https://drybox-adrian.online.

### 7. Documentation
I wrote and reviewed the project documentation, including the deployment instructions and architecture description.

I used Claude to help organise and draft some sections of the documentation, but I checked the information against the actual implementation and made corrections where necessary.

## My own audit notes
I understand how the different parts of the system work together, from the Raspberry Pi collecting sensor readings to the MQTT broker forwarding the data to the FastAPI server, where it is processed and stored before being displayed on the dashboard.

I gained practical experience working with the Raspberry Pi, connecting sensors through the MCP3008, reading analogue values from the FSR402 and using those readings to determine whether cookies are present in the box.

One of the most useful parts of the project was troubleshooting. I had to investigate problems with MQTT communication, Python environments, sensor readings and the dashboard. This helped me understand how the different components interact rather than just focusing on individual pieces of code.

I also learned a lot about deploying an application to a cloud server. Setting up AWS, configuring the domain, securing MQTT with TLS and password authentication, and getting the Raspberry Pi communicating with the remote server gave me experience beyond simply running an application locally.

I used AI as a development aid, but I still had to understand how the code fitted into the project, configure the hardware and infrastructure, test the functionality and investigate problems when things did not work as expected.